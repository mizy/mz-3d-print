<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>模块化料盘｜项目导览</title>
<style>
:root{color-scheme:light;--ink:#142d38;--muted:#496475;--teal:#0e6b63;--line:#cddde0;--paper:#fff;--wash:#e8f2ee;--hidden:#728795;--badge:#065a53;--warn:#795125}*{box-sizing:border-box}
html{scroll-behavior:smooth}body{margin:0;background:#eff5f4;color:var(--ink);font:16px/1.55 system-ui,-apple-system,"PingFang SC","Noto Sans CJK SC",sans-serif}
h1,h2,h3,p{margin:0}h1,h2,h3{line-height:1.16}a{color:var(--teal);text-underline-offset:3px}button,select{font:inherit;background:#f7fbfa;color:var(--ink);border:1px solid #a8c0c3;border-radius:8px;padding:7px 10px;cursor:pointer}button:hover,select:hover{background:#e4f1ed}:focus-visible{outline:3px solid #268976;outline-offset:3px}
header{border-top:6px solid var(--teal);border-bottom:1px solid var(--line);background:#fbfdfd}.wrap{max-width:1350px;margin:auto;padding:0 24px}.head{display:flex;gap:16px;justify-content:space-between;flex-wrap:wrap;padding-block:13px}nav{display:flex;gap:13px;flex-wrap:wrap;font-size:.88rem}.head strong{color:var(--teal);letter-spacing:.065em;font-size:.91rem}.hero{margin-top:22px;padding:clamp(20px,5vw,50px);border:1px solid var(--line);border-radius:25px;background:linear-gradient(122deg,#fff,#e0efe9 90%)}.kicker{font-size:.76rem;font-weight:800;letter-spacing:.11em;color:var(--teal);margin-bottom:8px}.hero h1{font-size:clamp(2.16rem,5vw,4.25rem);letter-spacing:-.048em}.intro,.hero .lead{margin-top:10px;color:var(--muted);max-width:76ch}.chips{display:flex;flex-wrap:wrap;gap:7px;margin-top:17px}.chip{background:#d7e9df;padding:5px 10px;border-radius:20px;font-size:.78rem;font-weight:720}.chip.warn{background:#f2e8d9;color:var(--warn)}
section{margin-top:38px;scroll-margin-top:12px}section>h2{font-size:clamp(1.6rem,4vw,2.65rem);letter-spacing:-.035em}.viewer{display:grid;grid-template-columns:minmax(0,1fr) 290px;margin-top:14px;border:1px solid var(--line);border-radius:20px;background:#fff;overflow:hidden}.stage{min-width:0;border-right:1px solid var(--line);background:radial-gradient(ellipse at 47% 40%,#fff,#e6f1ef 72%,#dceae7);position:relative}.stage canvas{display:block;width:100%;height:clamp(285px,44vw,590px);touch-action:none;cursor:grab;outline-offset:-4px}.stage canvas:active{cursor:grabbing}.stage-label{position:absolute;left:13px;bottom:10px;font-size:.74rem;pointer-events:none;color:#3d615a;background:#e6f3eecc;border-radius:4px;padding:3px 6px}.control{padding:15px;min-width:0}.control label[for="part"]{display:block;font-size:.86rem;font-weight:700}.control select{display:block;width:100%;margin:5px 0 11px}.buttonrow{display:flex;flex-wrap:wrap;gap:6px;margin:5px 0 10px}.buttonrow button{font-size:.84rem;padding:5px 8px}.check{font-size:.87rem;color:var(--muted);display:block;margin:8px 0}.status{padding:9px;background:#ecf4f0;color:#305e52;font-size:.84rem;border-radius:8px}.filename{overflow-wrap:anywhere;font: .76rem/1.5 system-ui;margin-top:10px}.legend,.provenance,.sheet{border:1px solid var(--line);background:var(--paper);border-radius:17px;padding:15px;margin-top:13px}.legend{display:flex;gap:7px 19px;flex-wrap:wrap;align-items:center;font-size:.83rem;color:var(--muted)}.line{display:inline-block;height:0;width:22px;border-top:2px solid #192e41;margin:0 5px 2px 0}.line.dash{border-top:1px dashed var(--hidden)}.line.dimension{border-color:#137b80}.line.lead{border-color:#a85a22}.legend small{flex-basis:100%}.sheet{padding:clamp(11px,2vw,19px);margin-top:14px}.sheet-head{display:flex;gap:11px;align-items:baseline;justify-content:space-between;flex-wrap:wrap}.sheet-number{color:var(--teal);font-size:.72rem;font-weight:800;letter-spacing:.05em}.sheet h3{font-size:1.55rem}.sheet-note{font-size:.85rem;color:var(--muted);margin-top:5px}.ortho{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:9px;margin-top:9px}.view{min-width:0;margin:0;background:#f4f8fa;border:1px solid #d9e4e7;border-radius:11px;overflow:hidden}.view figcaption{font-weight:700;padding:9px 9px 0;font-size:.84rem}.view figcaption small{font-weight:400;color:var(--muted);display:block}.view svg{width:100%;height:auto;display:block}.view .vline{stroke:#20384a;stroke-width:1.06;fill:none}.view .hline{stroke:var(--hidden);stroke-width:.75;stroke-dasharray:2.5 2.7;fill:none}.hide-hidden .view .hline{display:none}.view .dim{stroke:#137a7d;stroke-width:.75;fill:none}.view .leader{stroke:#a85a22;stroke-width:1.03;fill:none}.view .dv,.view .anchor-label{font-size:11px;fill:#165b62;font-weight:680}.view .anchor-label{fill:#fff;font-size:9.6px}.callouts{display:flex;flex-wrap:wrap;gap:7px;margin-top:10px}.callout{min-width:0;flex:1 1 220px;padding:8px 10px;color:var(--muted);font-size:.83rem;border-radius:8px;background:#f3f7f6}.callout strong{color:var(--ink)}.dot{display:inline-flex;width:19px;height:19px;align-items:center;justify-content:center;margin-right:5px;font-size:11px;border-radius:50%;background:#a85a22;color:#fff}.note{margin:12px 0;padding:8px 11px;background:#f4eee5;border-left:3px solid #a1663f;border-radius:0 8px 8px 0;color:#64472e;font-size:.89rem}.provenance ul{columns:2;column-gap:30px;padding-left:23px;margin:6px 0}.provenance li{break-inside:avoid;overflow-wrap:anywhere;font-size:.83rem;padding:3px 0}.provenance code{display:block;word-break:break-all;font: .74rem/1.4 monospace;color:var(--muted)}footer{margin:30px 0 0;border-top:1px solid var(--line);padding:17px 0;color:var(--muted);font-size:.78rem}
@media(max-width:900px){.viewer{grid-template-columns:1fr}.stage{border-right:0;border-bottom:1px solid var(--line)}.ortho{grid-template-columns:repeat(3,minmax(0,1fr))}}@media(max-width:620px){.wrap{padding-inline:10px}.hero{border-radius:17px}.head{gap:8px}.ortho{grid-template-columns:1fr}.view svg{max-height:250px}.provenance ul{columns:1}.callout{flex-basis:100%}}@media print{body{background:white}header,.viewer{display:none}.sheet{break-inside:avoid}.wrap{padding-inline:0}.view{break-inside:avoid}section{margin-top:18px}.ortho{grid-template-columns:repeat(3,minmax(0,1fr))}}

.navcube { position: relative; width: 108px; height: 108px; perspective: 500px; touch-action: none; cursor: grab; border-radius: 16px; }
.navcube:active { cursor: grabbing; }
.cube { pointer-events: none; position: absolute; width: 56px; height: 56px; top: 26px; left: 26px; transform-style: preserve-3d; }
.cube-region { pointer-events: auto; position: absolute; top: 50%; left: 50%; display: grid; place-items: center; padding: 0; border: 0; background: #253934; color: #d1e5de; box-shadow: inset 0 0 0 .5px #ffffff2b; font-size: 11px; backface-visibility: hidden; -webkit-backface-visibility: hidden; touch-action: none; user-select: none; }
.cube-region.edge-region { background: #435b53; }
.cube-region.corner-region { background: #62776d; clip-path: polygon(50% 0, 100% 100%, 0 100%); }
.cube-region:hover, .cube-region:active { background: #8dcbb0; color: #142a22; }
.axis-overlay { position: absolute; inset: 0; overflow: visible; pointer-events: none; }
.axis-edge { stroke-width: 1.7; stroke-linecap: round; }
.axis-edge.axis-x, .axis-dot.axis-x { stroke: #ff8080; fill: #ff8080; }
.axis-edge.axis-y, .axis-dot.axis-y { stroke: #8ee6a8; fill: #8ee6a8; }
.axis-edge.axis-z, .axis-dot.axis-z { stroke: #7fb0ff; fill: #7fb0ff; }
.axis-label { font-size: 9px; font-weight: 700; text-anchor: middle; dominant-baseline: middle; }
.axis-label.axis-x { fill: #ff8080; }
.axis-label.axis-y { fill: #8ee6a8; }
.axis-label.axis-z { fill: #7fb0ff; }
.context-menu { position: fixed; z-index: 6; min-width: 212px; max-width: min(288px, calc(100vw - 16px)); padding: 6px; border-radius: 14px; display: grid; gap: 2px; font-size: 12px; }
.context-menu-title { padding: 7px 10px 6px; color: var(--muted); font-size: 11px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.context-menu-item { display: flex; align-items: center; min-height: 38px; padding: 8px 10px; border: 0; border-radius: 9px; background: transparent; color: var(--text); text-align: left; font-size: 12px; }
.context-menu-item:hover:not(:disabled), .context-menu-item:focus-visible { background: #ffffff12; outline: none; }
.context-menu-sep { height: 1px; margin: 4px 6px; background: var(--line); }
.context-menu-styles { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 4px; padding: 2px 4px 4px; }
.context-menu-styles button { min-height: 34px; padding: 4px 2px; border: 1px solid #ffffff12; border-radius: 8px; background: #0f161c; color: #b9c6cc; font-size: 11px; }
.context-menu-styles button:hover { background: #1b262e; }
.context-menu-styles button[aria-pressed="true"] { border-color: #b7fbd855; background: #16241f; color: var(--accent); }
.mz-nav{position:absolute;top:9px;right:12px;z-index:2;display:grid;justify-items:center;gap:1px}
.mz-nav .navcube{background:#e8f0eeb8;border:1px solid #a3b9b1}
.mz-nav .cube-region{min-height:0;margin:0;border-radius:0;line-height:1}
.mz-nav .cube-region.corner-region{background:#62776d;clip-path:polygon(50% 0,100% 100%,0 100%)}
.mz-projection{display:flex;gap:3px;padding:3px;background:#e8f0ee;border:1px solid #a3b9b1;border-radius:7px}
.mz-projection button{min-height:26px;padding:2px 6px;border-radius:4px;font-size:11px}
.mz-projection button[aria-pressed=true]{background:#285c50;color:white}
#contextMenu{z-index:100;background:#15222a;color:#e4eef0;--line:#3d515b;--text:#e4eef0;--muted:#97adb8;--accent:#b7fbd8;border:1px solid #53717c;box-shadow:0 10px 28px #0a1b2960}
#contextMenu[hidden]{display:none}
#contextMenu button{margin:0;width:100%;cursor:pointer}
.hline.cad-hidden-circle{fill:none;stroke:#728795;stroke-width:1;stroke-dasharray:3 3}.drawer-study-table{border-collapse:collapse;width:100%;margin-top:11px;font-size:.85rem}.drawer-study-table th,.drawer-study-table td{text-align:left;padding:7px;border-bottom:1px solid #d9e4e7}.drawer-study-table th{background:#edf5f3}.action-link{display:inline-flex;line-height:1.5;border-radius:6px;padding:7px 11px;background:#edf5f5;text-decoration:underline;text-underline-offset:3px;align-items:center}#upper-print .buttonrow{margin-bottom:14px}#strength>section,#strength>figure{background:white;border:1px solid #d9e4e7;border-radius:12px;padding:clamp(12px,2vw,24px);margin:14px 0;min-width:0}#strength .table{overflow-x:auto}#strength table{border-collapse:collapse;width:100%;font-size:.89rem}#strength td,#strength th{padding:8px;text-align:left;border-bottom:1px solid #d9e4e7}#strength img{max-width:100%;height:auto;display:block;margin:8px auto}#strength .risk{border-left:4px solid #bb7a37}</style><style>.variants{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(230px,100%),1fr));gap:12px}.variants p,.sheet p{margin-top:8px}.subtle{font-size:.87rem;color:var(--muted)}.resources{margin-top:10px}.review-grid{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(min(310px,100%),1fr));margin-top:12px}.review-grid .view svg{max-height:none}.kicker{letter-spacing:.08em}</style>
</head><body><header><div class="wrap head"><strong>模块化料盘</strong><nav aria-label="项目目录"><a href="#models">型号与模型</a><a href="#review3d">3D 预览</a><a href="#operation">使用与校准</a><a href="#design">三视图</a><a href="#resources">项目资料</a></nav></div></header>
<main class="wrap"><div class="hero"><p class="kicker">项目导览</p><h1>模块化料盘</h1><p class="lead">一个共享筒与卡扣，两款盘面。宽、窄半盘独立导出，可换盘面设计，不改装配基准。</p></div>
<section id="models"><p class="kicker">01 / 型号</p><h2>共享基准、香奈儿与 LV</h2><div class="variants" id="variants"></div></section>
<section id="review3d"><p class="kicker">02 / 模型</p><h2>料盘三维预览</h2>
<div class="viewer">
 <div class="stage" id="stage"><canvas id="scene" role="img" tabindex="0" aria-label="CAD 模型的可旋转三维预览"></canvas><div class="mz-nav" aria-label="视角导航">    <div id="navCube" class="navcube" tabindex="0" role="group" aria-label="导航立方体：点击面、棱或角切换视角，拖动或按方向键旋转。数字 1 到 6 切换六面，Home 回到等轴视图。">
      <div class="cube"></div>
      <svg class="axis-overlay" aria-hidden="true" focusable="false">
        <line class="axis-edge axis-x" /><line class="axis-edge axis-y" /><line class="axis-edge axis-z" />
        <circle class="axis-dot axis-x" r="2.6" /><circle class="axis-dot axis-y" r="2.6" /><circle class="axis-dot axis-z" r="2.6" />
        <text class="axis-label axis-x">X</text>
        <text class="axis-label axis-y">Z</text>
        <text class="axis-label axis-z">−Y</text>
      </svg>
    </div>

<div class="mz-projection" role="group" aria-label="相机投影">
  <button type="button" id="mz-ortho" aria-pressed="true">正交</button>
  <button type="button" id="mz-perspective" aria-pressed="false">透视</button>
</div></div></div>
 <div class="control"><label for="part">显示模型</label><select id="part"></select><div class="buttonrow"><button type="button" data-camera="iso">斜视</button><button type="button" data-camera="front">从前</button><button type="button" data-camera="back">从后</button><button type="button" data-camera="top">筒侧</button><button type="button" data-camera="bottom">盘外侧</button><button type="button" data-camera="side">从右</button><button type="button" id="reset">复位</button></div>
 <div class="buttonrow"><button type="button" id="zoom-out" aria-label="缩小">−</button><button type="button" id="zoom-in" aria-label="放大">＋</button></div>

 <p id="pick-state" class="sheet-note" aria-label="部件状态"></p><p id="status" role="status" class="status">正在加载模型…</p><p class="filename" id="view-file"></p>
 </div>
</div></section>

<section id="operation"><p class="kicker">03 / 使用</p><h2>看余量、收线头</h2>
<div class="variants"><article class="sheet"><h3>余量刻度窗</h3><p>从盘外看窗中线卷的外缘，对照旁边的克数。刻度按卷绕截面积估算，当前以 <strong>1 kg、纸芯外径 88 mm、满卷外径 184 mm</strong> 为示例，标有 100、250、500、750、1000 g。不同材质、卷宽或绕线松紧需要重新校准，刻度不是称重结果。</p><p class="subtle">以纸芯和满卷实测外径重建参数，克数对应的半径不是等间距。</p></article>
<article class="sheet"><h3>四向卡线槽</h3><p>每个半盘每隔 <strong>90°</strong> 一处。把停用的 1.75 mm 线头穿过 Ø3.2 mm 的圆形入口，再往 1.55 mm 的窄端滑紧；拿出时退回宽端。不再使用细弹片。装入 AMS 前先释放线头，送退丝时不经过卡线槽。</p><p class="subtle">紧度和取放手感尚待实物试配。先打印验证一处，再打整对。</p></article></div>
</section>
<section id="design"><p class="kicker">04 / 图纸</p><h2>所选模型三视图</h2><p class="intro">尺寸单位：mm。刻度窗和卡线槽在外侧视图中标注。</p><div class="review-grid" id="sheets"></div></section>
<section id="resources"><p class="kicker">05 / 项目资料</p><h2>参数与装配</h2><div class="provenance"><ul><li><a href="Shared/README.md">共享结构与原生 STEP</a></li><li><a href="Chanel/README.md">香奈儿盘面与原交付资料</a></li><li><a href="LV/README.md">LV 盘面、筒壁及装配资料</a></li><li><a href="Shared/Source/scale_parking.json">刻度和卡槽参数</a></li><li><a href="Shared/Notes/parking-fit.json">卡线槽 CAD 装配检查</a></li><li><a href="Shared/Source/build_scale_parking_review.py">生成可编辑参数 STEP 的源码</a></li><li><a href="README.md">项目目录与复现</a></li></ul></div></section>
</main><div id="contextMenu" class="context-menu" role="menu" aria-label="模型操作" tabindex="-1" hidden></div>
<script type="application/json" id="cad-data"><!-- CAD_DATA --></script>
<script>
'use strict';
const CAD=JSON.parse(document.getElementById('cad-data').textContent),$=id=>document.getElementById(id);
function make(t,txt){const n=document.createElement(t);if(txt!==undefined)n.textContent=txt;return n}
function svg(t,a){const n=document.createElementNS('http://www.w3.org/2000/svg',t);for(const [k,v] of Object.entries(a))n.setAttribute(k,v);return n}
for(const group of CAD.groups){
 const card=make('article');card.className='sheet';card.append(make('h3',group.title),make('p',group.desc));
 if(group.keys.length){const tools=make('p');tools.className='buttonrow';for(const k of group.keys){const b=make('button',CAD.parts[k].short);b.type='button';b.onclick=()=>{let s=$('part');if(s.disabled)return;s.value=k;s.dispatchEvent(new Event('change'));$('review3d').scrollIntoView({block:'start'})};tools.append(b)}card.append(tools)}
 const ul=make('ul');for(const x of group.links){const li=make('li'),a=make('a',x.title);a.href=x.href;li.append(a);ul.append(li)}card.append(ul);$('variants').append(card)
}
function drawings(key){
 const p=CAD.parts[key]||CAD.parts.assembly; const target=$('sheets');target.replaceChildren();
 const scale=Math.min(...p.views.flatMap(v=>[266/v.extent[0],218/v.extent[1]]));
 for(const v of p.views){
  const f=make('figure');f.className='view';const cap=make('figcaption',v.title);cap.append(make('small',v.axes+' · '+v.extent.map(x=>Number(x.toFixed(2))).join(' × ')+' mm'));f.append(cap);
  const x=(320-v.extent[0]*scale)/2,y=(270+v.extent[1]*scale)/2;
  const X=u=>x+scale*u,Y=u=>y-scale*u;
  const g=svg('svg',{viewBox:'0 0 320 270',role:'img','aria-label':p.title+' '+v.title,'data-mm-scale':scale});
  const paths=v.layers[0].filter(l=>l.length>1).map(l=>'M'+l.map(([u,w])=>X(u).toFixed(2)+','+Y(w).toFixed(2)).join('L'));
  g.append(svg('path',{d:paths.join(''),class:'vline','stroke-linejoin':'round'}));
  for(const [u,w,r] of v.visible_full_circles)g.append(svg('circle',{cx:X(u),cy:Y(w),r:r*scale,class:'vline'}));
  for(const a of v.callouts||[]){const xx=X(a.at[0]),yy=Y(a.at[1]);g.append(svg('path',{d:'M'+xx+','+yy+'L'+a.to.join(',')+'h'+(a.to[0]<150?-10:10),class:'leader'}));const n=svg('text',{x:a.to[0],y:a.to[1]-5,'text-anchor':'middle',class:'dv'});n.textContent=a.title;g.append(n)}
  f.append(g);target.append(f);
 }
}
$('part').addEventListener('change',e=>drawings(e.target.value));drawings('assembly');
</script><script id="mz-viewer-runtime"><!-- CAD_RUNTIME --></script></body></html>
