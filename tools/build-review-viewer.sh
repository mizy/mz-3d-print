#!/usr/bin/env bash
# Stage the shared inline bundle and its provenance; this does not edit project HTML.
set -euo pipefail
if [ "$#" -ne 5 ]; then
  echo "usage: $0 PACKAGE.tgz REGISTRY-METADATA.json VIEWER-CHECKOUT ESBUILD OUTPUT-DIR" >&2
  exit 2
fi
absolute() { python3 -c 'import os,sys; print(os.path.abspath(sys.argv[1]))' "$1"; }
tarball=$(absolute "$1")
release=$(absolute "$2")
viewer=$(absolute "$3")
esbuild=$(absolute "$4")
out=$(absolute "$5")
src=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
revision=$(git -C "$viewer" rev-parse HEAD)
bundler=$("$esbuild" --version)
python3 - "$release" "$tarball" "$revision" <<'PY'
import base64, hashlib, json, sys
from pathlib import Path
release, tarball, revision = sys.argv[1:]
meta = json.loads(Path(release).read_text())
assert meta["gitHead"] == revision, "use the UI source at the published gitHead"
actual = "sha512-" + base64.b64encode(hashlib.sha512(Path(tarball).read_bytes()).digest()).decode()
assert meta["dist.integrity"] == actual, "tarball differs from registry integrity"
PY
mkdir -p "$work/node_modules/@mizy/mz-3d-viewer" "$out"
tar xzf "$tarball" -C "$work/node_modules/@mizy/mz-3d-viewer" --strip-components=1
ln -s "$viewer/node_modules/three" "$work/node_modules/three"
# Use committed sources rather than any uncommitted edits in the viewer checkout.
git -C "$viewer" archive "$revision" src | tar xf - -C "$work"
cp "$src/review-viewer.mjs" "$work/"
cd "$work"
# The guides open directly from file://, so the SDK's edge worker must be inline.
# Only adapt its URL. The bundled worker is the original verified package artifact.
python3 - <<'PREPARE'
import base64, json, re
from pathlib import Path
dist = Path("node_modules/@mizy/mz-3d-viewer/dist-lib")
entry = dist / "index.js"
text = entry.read_text()
pattern = r'new URL\("(assets/edges\.worker-[^"]+\.js)", import\.meta\.url\)\.href'
hits = re.findall(pattern, text)
assert len(hits) == 1, "unexpected SDK edge worker entry"
worker = re.sub(rb'(?m)^//# sourceMappingURL=.*$', b'', (dist / hits[0]).read_bytes())
encoded = json.dumps(base64.b64encode(worker).decode())
Path("inline-worker.mjs").write_text(
    "let workerUrl; export const mzEdgeWorkerUrl = () => workerUrl ??= "
    "URL.createObjectURL(new Blob([Uint8Array.from(atob(" + encoded +
    "), c => c.charCodeAt(0))], {type:'text/javascript'}));\n"
)
worker_call = r'new Worker\(new URL\(\s*/\* @vite-ignore \*/\s*' + pattern + r',\s*"" \+ import\.meta\.url\s*\), \{ type: "module" \}\)'
updated, count = re.subn(worker_call, "new Worker(mzEdgeWorkerUrl())", text)
assert count == 1, "unexpected SDK edge worker call"
entry.write_text(updated)
PREPARE
# Expose the existing internal face binding to our pre-tessellated offline data.
# This uses the same WeakMap as the released stage, not a second copy of it.
python3 - <<'EXPORT'
from pathlib import Path
p = Path("node_modules/@mizy/mz-3d-viewer/dist-lib/index.js")
s = p.read_text()
assert s.count("function bindCadPart(geometry, part)") == 1
p.write_text(s + "\nexport { bindCadPart };\n")
EXPORT
"$esbuild" review-viewer.mjs --bundle --minify --format=iife --target=chrome113 \
  --define:import.meta.url=mzReviewBaseUrl --banner:js='const mzReviewBaseUrl = document.baseURI;' \
  --inject:./inline-worker.mjs --alias:@viewer-ui="$work/src" --outfile="$out/mz-viewer.runtime.js"
python3 - "$release" "$out" "$bundler" <<'PY'
import hashlib, json, sys
from pathlib import Path
release, out, esbuild = sys.argv[1:]
meta = json.loads(Path(release).read_text())
pkg = json.loads(Path("node_modules/@mizy/mz-3d-viewer/package.json").read_text())
three = json.loads(Path("node_modules/three/package.json").read_text())
assert pkg["name"] == "@mizy/mz-3d-viewer" and pkg["version"] == meta["version"]
out = Path(out)
bundle = (out / "mz-viewer.runtime.js").read_bytes()
(out / "mz-viewer-runtime.json").write_text(json.dumps(dict(
    library=pkg["name"], version=pkg["version"], revision=meta["gitHead"],
    integrity=meta["dist.integrity"], registry="https://npm.pkg.github.com",
    renderer="WebGPU", three=three["version"], esbuild=esbuild, byteLength=len(bundle),
    sha256=hashlib.sha256(bundle).hexdigest(), offline=True,
    uiSources="NavCube, context menu and canvas selection from the package revision",
    meshSource="current signed STEP mesh"
), indent=2) + "\n")
PY
