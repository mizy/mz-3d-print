"""Private loopback-only image-to-STL application."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'
MAX_BODY = 20 * 1024 * 1024
TTL = 1800
STATIC_TYPES = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
                '.css': 'text/css; charset=utf-8'}
ARTIFACTS = {'relief.stl': 'model/stl', 'relief.preview.png': 'image/png',
             'relief.height.png': 'image/png', 'relief.json': 'application/json',
             'relief.layers.bin': 'application/octet-stream'}
FILE_ROUTE = re.compile(r'/result/([a-f0-9]{32})/(relief\.(?:stl|preview\.png|height\.png|layers\.bin|json))')


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port, output_dir):
        super().__init__(('127.0.0.1', port), Handler)
        self.authority = f'127.0.0.1:{self.server_port}'
        self.output_dir = Path(output_dir)
        self.slot = threading.BoundedSemaphore(1)
        self.results = {}
        self.lock = threading.Lock()

    def service_actions(self):
        with self.lock:
            self.prune()

    def prune(self):
        for key, end in list(self.results.items()):
            if end <= time.monotonic() or len(self.results) > 8:
                shutil.rmtree(self.output_dir / key, ignore_errors=True)
                self.results.pop(key, None)


class Handler(BaseHTTPRequestHandler):
    def address_string(self):
        return 'localhost'

    def log_message(self, format, *args):
        pass  # Avoid logging local image names or result URLs.

    def end_headers(self):
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Security-Policy',
                         "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self'; "
                         "img-src 'self' blob: data:; worker-src 'self' blob:; "
                         "connect-src 'self'; frame-ancestors 'none'; form-action 'none'")
        super().end_headers()

    def send_bytes(self, payload, mime, status=200, name=None):
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(payload)))
        if name:
            self.send_header('Content-Disposition', f'attachment; filename="{name}"')
        self.end_headers()
        self.wfile.write(payload)

    def json_response(self, result, status=200):
        self.send_bytes(json.dumps(result, ensure_ascii=False).encode(), 'application/json; charset=utf-8', status)

    def do_GET(self):
        if self.headers.get('Host') != self.server.authority:
            return self.json_response({'error': '只允许本机访问'}, 403)
        path = urlsplit(self.path).path
        match = FILE_ROUTE.fullmatch(path)
        if match:
            key, name = match.groups()
            with self.server.lock:
                self.server.prune()
                if key in self.server.results:
                    payload = (self.server.output_dir / key / name).read_bytes()
                else:
                    return self.json_response({'error': '结果已过期，请重新生成'}, 404)
            return self.send_bytes(payload, ARTIFACTS[name], name=name if name.endswith('.stl') else None)
        if path == '/':
            path = '/index.html'
        if path in ('/index.html', '/app.css', '/app.js', '/viewer.js', '/layer-editor.js') or re.fullmatch(r'/assets/[\w.-]+\.js', path):
            f = WEB / path[1:]
            if f.is_file():
                return self.send_bytes(f.read_bytes(), STATIC_TYPES[f.suffix])
        self.json_response({'error': '找不到该资源'}, 404)

    def publish(self, key, report):
        with self.server.lock:
            self.server.results[key] = time.monotonic() + TTL
            self.server.prune()
        root = f'/result/{key}/relief'
        self.json_response({'stl': root+'.stl','preview': root+'.preview.png',
                            'height': root+'.height.png','qa': root+'.json',
                            'layers': root+'.layers.bin','edit': f'/edit/{key}',
                            'grid_xy': report['grid_xy'],'bounds_mm': report['bounds_mm'],
                            'reference_z_mm': report['height_levels']['reference_z_mm'],
                            'base_mm': report['base_mm'], 'height_levels': report['height_levels'],
                            'triangles': report['triangles'], 'sha256': report['sha256']}, 201)

    def update_layers(self, key):
        import numpy as np
        from PIL import Image
        from relief import preview, write_stl
        source=self.server.output_dir/key
        with self.server.lock:
            self.server.prune()
            if key not in self.server.results:
                return self.json_response({'error':'此结果已过期，请重新生成'},404)
            qa=json.loads((source/'relief.json').read_text())
            before=(source/'relief.layers.bin').read_bytes()
        try: size=int(self.headers.get('Content-Length','0'))
        except ValueError: size=-1
        if size!=len(before) or size>1024**2:
            return self.json_response({'error':'层图尺寸不匹配'},400)
        self.connection.settimeout(15)
        data=self.rfile.read(size)
        if len(data)!=size or max(data,default=8)>7:
            return self.json_response({'error':'层图只接受 0 到 7 档'},400)
        if not self.server.slot.acquire(blocking=False):
            return self.json_response({'error':'正在处理另一份浮雕，请稍后重试'},429)
        token=secrets.token_hex(16)
        work=self.server.output_dir/token
        try:
            work.mkdir()
            w,h=qa['grid_xy']
            x,y=qa['bounds_mm'][:2]
            bins=np.frombuffer(data,dtype=np.uint8).reshape(h,w)
            steps=np.array(qa['height_levels']['heights_mm'])
            z=steps[bins[::-1]]
            result=write_stl(work/'relief.stl',z,x,y)
            original=qa.get('editing',{}).get('original_sha256',qa['sha256'])
            qa.update(result)
            qa['editing']={'original_sha256':original,'edited_samples_this_save':sum(a!=b for a,b in zip(before,data))}
            qa['height_levels']['samples_per_level']=np.bincount(bins.ravel(),minlength=8).tolist()
            (work/'relief.json').write_text(json.dumps(qa,indent=2)+'\n')
            (work/'relief.layers.bin').write_bytes(data)
            Image.fromarray(np.uint16(np.rint(bins/7*65535))).save(work/'relief.height.png')
            preview(z,x,y,work/'relief.preview.png')
        except (ValueError,OSError):
            shutil.rmtree(work,ignore_errors=True)
            return self.json_response({'error':'无法生成修订版，原 STL 保持不变'},422)
        finally:
            self.server.slot.release()
        self.publish(token,qa)

    def do_POST(self):
        url = urlsplit(self.path)
        if (self.headers.get('Host') != self.server.authority or
                self.headers.get('Origin') != f'http://{self.server.authority}' or
                self.headers.get('X-Relief-Local') != '1'):
            return self.json_response({'error': '只接受此本机页面发出的请求'}, 403)
        edit=re.fullmatch(r'/edit/([a-f0-9]{32})',url.path)
        if edit:
            return self.update_layers(edit[1])
        if url.path != '/predict':
            return self.json_response({'error': '找不到该资源'}, 404)
        try:
            size = int(self.headers.get('Content-Length', '0'))
            query = parse_qs(url.query, max_num_fields=8)
            def dim(key, default, low, high):
                val = float(query.get(key, [default])[0])
                if not math.isfinite(val) or not low <= val <= high:
                    raise ValueError(key)
                return str(val)
            width = dim("width", 85, 10, 250)
            dimensions = ['--width-mm', width,
                          '--base-mm', dim('base', 1.6, .6, 8),
                          '--relief-mm', dim('relief', 1.2, .15, 6)]
            backend = query.get('model', ['native'])[0]
            if backend not in ('native', 'depth'):
                raise ValueError('model')
        except ValueError:
            return self.json_response({'error': '参数超出范围'}, 400)
        if not 0 < size <= MAX_BODY:
            return self.json_response({'error': '图片大小应在 20 MB 以内'}, 413)
        if not self.server.slot.acquire(blocking=False):
            return self.json_response({'error': '正在处理另一张图，请稍后重试'}, 429)
        key = secrets.token_hex(16)
        work = self.server.output_dir / key
        keep = False
        try:
            self.connection.settimeout(30)
            data = self.rfile.read(size)
            if len(data) != size:
                return self.json_response({'error': '图片上传不完整'}, 400)
            if not (data.startswith(b'\x89PNG\r\n\x1a\n') or data.startswith(b'\xff\xd8\xff') or
                    (data[:4] == b'RIFF' and data[8:12] == b'WEBP')):
                return self.json_response({'error': '请选择 PNG、JPEG 或 WebP 图片'}, 415)
            from PIL import Image
            from io import BytesIO
            try:
                with Image.open(BytesIO(data)) as im:
                    if im.width * im.height > 32_000_000 or max(im.size) > 12000:
                        return self.json_response({'error': '图片分辨率过大，请缩小后再试'}, 413)
                    rotated = im.getexif().get(274, 1) in (5, 6, 7, 8)
                    w, h = im.size[::-1] if rotated else im.size
                    if min(w, h) < 2 or max(w, h) / min(w, h) > 20:
                        return self.json_response({"error": "图片比例超出 20:1，请先裁切"}, 400)
                    if float(width)*h/w > 250:
                        return self.json_response({"error": "等比例底板深度超过 250 mm，请减小宽度"}, 400)
                # Pillow may consume PNG chunks while reading EXIF. Verify a fresh decoder.
                with Image.open(BytesIO(data)) as check:
                    check.verify()
            except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
                return self.json_response({'error': '图片损坏或无法解码'}, 400)
            args = []
            if backend == 'native':
                weights = [ROOT / 'checkpoints/native-coarse.safetensors', ROOT / 'checkpoints/native-detail.safetensors']
                if not all(p.is_file() for p in weights):
                    return self.json_response({'error': '本地实验模型权重不完整'}, 503)
                args = ['--mode', 'intuition-native', '--native-coarse-weights', str(weights[0]),
                        '--native-detail-weights', str(weights[1])]
            elif not (ROOT / '.runtime/model/model.safetensors').is_file():
                return self.json_response({'error': '未安装通用深度模型，可先选择浮雕实验模型'}, 503)
            work.mkdir()
            image = work / 'image'
            image.write_bytes(data)
            try:
                proc = subprocess.run([str(ROOT / 'relief'), str(image), str(work / 'relief.stl'),
                                       *dimensions, '--height-levels', '8', *args], capture_output=True, timeout=150, check=False)
            except subprocess.TimeoutExpired:
                return self.json_response({'error': '推理超时，可换较小的图片再试'}, 504)
            finally:
                image.unlink(missing_ok=True)
            if proc.returncode != 0:
                return self.json_response({'error': '本机推理未成功。请用运行说明确认 Python 环境，或换一张图重试。'}, 422)
            report = json.loads((work / 'relief.json').read_text())
            import numpy as np
            with Image.open(work/'relief.height.png') as im:
                bins=np.uint8(np.rint(np.asarray(im,dtype=np.float64)*7/65535))
            (work/'relief.layers.bin').write_bytes(bins.tobytes())
            keep = True
            self.publish(key,report)
        except (OSError, TimeoutError):
            self.close_connection = True
        finally:
            if not keep:
                shutil.rmtree(work, ignore_errors=True)
            self.server.slot.release()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8766)
    args=parser.parse_args()
    if not (WEB / 'viewer.js').is_file():
        parser.error('Missing web/viewer.js; run the viewer build in SKILL.md')
    with tempfile.TemporaryDirectory(prefix='local-relief-web-') as output_dir:
        with LocalServer(args.port, output_dir) as server:
            print(f'http://{server.authority}/', flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == '__main__':
    main()
