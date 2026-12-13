"""Merge Na­nally into the existing single index, retaining other accepted styles."""
import json,re,sys,html,os
from pathlib import Path
root=Path.home()/'projects/mz-3d-print/models/snack-organizer/latest'
source=root/'Source/Nanally'
def diagrams():
 f=[]
 audit_x_min=json.loads(Path('geometry.json').read_text())['bounds_xyz_mm'][0]
 for v in json.loads(Path('views.json').read_text()):
  # fixed common scale, same SVG viewBox and outer CSS as the other project drawings
  s,ox,oy=1.30,48,165
  w,h=v['extent']; xr=ox+s*w; yt=oy-s*h
  o=['<svg viewBox="0 0 420 205" role="img" aria-label="'+html.escape(v['title'])+'，尺寸单位毫米">']
  if v.get('raster'):
   o.append(f'<image href="QA/Nanally/ortho_{v['raster']}.jpg" x="{ox}" y="{yt}" width="{s*w}" height="{s*h}"/>')
  for kind,edges in zip(('vis','hid'),v.get('layers',[])):
   for line in edges:
    if len(line)>1:o.append('<path class="'+kind+'" d="M'+'L'.join(f'{ox+x*s:.3f} {oy-y*s:.3f}' for x,y in line)+'"/>')
  for x,y,r in v.get('visible_full_circles',[]):
   o.append(f'<circle class="vis" cx="{ox+x*s}" cy="{oy-y*s}" r="{r*s}"/>')
  o.append(f'<path class="ext" d="M{ox} {oy}v18 M{xr} {oy}v18 M{ox} {oy}h-19 M{ox} {yt}h-19"/>')
  o.append(f'<path class="dim" d="M{ox} {oy+16}H{xr} M30 {oy}V{yt}"/><text x="{(ox+xr)/2}" y="{oy+33}" text-anchor="middle">{w:g}</text><text x="18" y="{(oy+yt)/2}" text-anchor="middle" transform="rotate(-90 18 {(oy+yt)/2})">{h:g}</text>')
  if v['key']=='front':
   y0=yt+24*s;cx=-audit_x_min; x1=ox+(cx-24.5)*s;x2=ox+(cx+24.5)*s
   o.append(f'<path class="dim" d="M{x1} {yt-4}v-12 M{x2} {yt-4}v-12 M{x1} {yt-12}H{x2} M{x2+10} {yt}V{y0}"/><text x="{(x1+x2)/2}" y="{yt-19}" text-anchor="middle">49</text><text x="{x2+13}" y="{(yt+y0)/2}">24</text>')
  o.append('</svg>')
  f.append('<figure><figcaption>'+v['title']+' <small>'+v['axes']+'</small></figcaption>'+''.join(o)+'</figure>')
 return ''.join(f)
def main():
 part=json.loads(Path('part.json').read_text())
 p=root/'index.html'
 s=p.read_text()
 pattern=r'<script id="cad-data" type="application/json">(.*?)</script>'
 m=re.search(pattern,s,re.S)
 d=json.loads(m.group(1))
 if d['parts']['assembly']['name']!=part['name']:
  d['parts']['classic_b']=d['parts']['assembly']
  d['parts']['assembly']=part
  d['trays']=[dict(id='classic_b',mesh='classic_b',title=d['parts']['classic_b']['title'])]+d['trays']
 d['parts']['assembly']=part
 s=s[:m.start(1)]+json.dumps(d,separators=(',',':'),ensure_ascii=False)+s[m.end(1):]
 s=s.replace('<title>国风零食栏 · 模型评审</title>','<title>零食篮 · 模型评审</title>').replace('<h1>国风零食栏</h1><p>一套加大薄壁盒体，两款国风纹样，各有浮雕和原纹样镂空版。开放单列、前部取物缺口、平底，适合独立包装零食。</p>','<h1>零食篮</h1><p>开放单列、前部取物口和平底。可查看国风纹样，以及花田、街角等一体浮雕构型。</p>')
 audit=json.loads(Path('geometry.json').read_text())
 summary=f"面部与发束单独重塑。角色处起伏上限实测约 {audit['max_portrait_projection_mm']:.2f} mm；最大外宽约 {audit['actual_max_width_mm']:.2f} mm。"
 sec='''<section id="nanally-style"><h2>娜娜莉 · 伊波恩街角</h2><p>篮体基准 250 × 100 × 70 mm · 灰白大理石单色 · 一体浮雕。人物长侧：娜娜莉与古董店。取物口下是小爪印。另一长侧：虎耳眼镜徽章、两间店铺和两组小蜂窝。<a href="STEP/NTE_Nanally_Snack_Basket.step">打开 STEP</a> · <a href="QA/Nanally/geometry.json">几何校验</a></p>
 <p>保留 49 × 24 mm 取物口与 2.8 mm 平底。仅人物侧浮雕向外加高，内腔和底座不改；蜂窝不切到下缘、顶沿、四角和内侧筋。已回读为单一实体；没有切片或实物承载验证。</p>
 <p>'''+summary+'''</p>
 <div class="comparison">
 <figure><img src="QA/Nanally/revision.jpg" alt="设计稿、旧浅浮雕与本次重塑后的 STEP 同视角对比"><figcaption>前后版本使用同一打光与角度对比；人物侧的起伏变化来自几何。</figcaption></figure>
 <figure><img src="QA/Nanally/relief-depth.jpg" alt="实际 STEP 外表面高度图"><figcaption>实模高度图：颜色越浅，浮雕越高；浅色顶沿和底边属于篮体，不是浮雕。看图时以右下毫米标尺为准。</figcaption></figure>
 <figure><img src="QA/Nanally/comparison.jpg" alt="确认效果稿与 STEP 渲染对照，两张长侧和正面"><figcaption>同视角对照：效果图与 STEP 几何。两侧均有一体浮雕，对侧中区为本次新增的街景与徽章。</figcaption></figure>
 <figure><img src="QA/Nanally/perspective.jpg" alt="娜娜莉零食篮 STEP 斜视实模"><figcaption>实际 STEP 斜视</figcaption></figure>
 </div><h3>STEP 三视图</h3><p>毫米；三视图同尺度。按回读 STEP 生成正投影；尺寸取自实体。看不到的内部轮廓未补画。</p><div class="views">'''+diagrams()+'''</div>
 <p><a href="Source/Nanally/concept.png">已确认效果稿</a> · <a href="https://nte.perfectworld.com/cn/article/news/gamenews/20240830/252540.html">官方角色造型参考</a></p></section>'''
 if '<section id="nanally-style">' in s:
  s=re.sub(r'<section id="nanally-style">.*?</section>',lambda _:sec,s,flags=re.S,count=1)
 else:
  idx=s.index('<section id="print">')
  s=s[:idx]+sec+'\n'+s[idx:]
 required=['QA/Nanally/revision.jpg','QA/Nanally/relief-depth.jpg','QA/Nanally/ortho_front.jpg','QA/Nanally/ortho_top.jpg','QA/Nanally/ortho_right.jpg','STEP/NTE_Nanally_Snack_Basket.step','QA/Nanally/comparison.jpg','QA/Nanally/perspective.jpg','QA/Nanally/geometry.json','Source/Nanally/concept.png']
 assert all((root/f).stat().st_size for f in required)
 new=p.with_suffix('.next-html'); new.write_text(s)
 os.replace(new,p)
if __name__=='__main__':main()
