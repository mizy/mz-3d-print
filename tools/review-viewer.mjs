import { bindCadPart, createModelViewer } from '@mizy/mz-3d-viewer';
import { Group, BufferGeometry, BufferAttribute, Color, Mesh, MeshStandardMaterial, DoubleSide, SRGBColorSpace } from 'three/webgpu';
// These UI controls are from the same source revision as the published SDK.
import { createNavCube } from '@viewer-ui/ui/navCube';
import { createContextMenu } from '@viewer-ui/ui/contextMenu';
import { bindCanvasClick } from '@viewer-ui/interaction/picking/canvasSelection';

const byId = id => document.getElementById(id);
const colors = {side:2724239,front:5208749,rear:3033710,drawer:9217687,hardware:14054707,grip:16181709};
const kinds = {side:'侧板',front:'前梁',rear:'后板',drawer:'抽屉',hardware:'锁件',grip:'拉手'};
const format = new Intl.NumberFormat('zh-CN',{maximumFractionDigits:4});
const decode = encoded => Uint8Array.from(atob(encoded), c => c.charCodeAt(0)).buffer;

function makeMesh(model) {
  const root = new Group();
  for (const mesh of model.meshes) {
    const source = new Int16Array(decode(mesh.v));
    const vertices = new Float32Array(source.length);
    for (let i=0; i<source.length; i+=3) {
      vertices[i] = source[i]*model.quantum;
      vertices[i+1] = source[i+2]*model.quantum;
      vertices[i+2] = -source[i+1]*model.quantum;
    }
    const geometry = new BufferGeometry();
    geometry.setAttribute('position',new BufferAttribute(vertices,3));
    const index = new Uint32Array(decode(mesh.i));
    geometry.setIndex(new BufferAttribute(index,1));
    if (mesh.rgb) {
      const rgb = new Uint8Array(decode(mesh.rgb));
      if (rgb.length !== vertices.length) throw new Error('预览顶点和颜色数不一致');
      const values = new Float32Array(rgb.length), color = new Color();
      for (let i=0;i<rgb.length;i+=3) color.setRGB(rgb[i]/255,rgb[i+1]/255,rgb[i+2]/255,SRGBColorSpace).toArray(values,i);
      geometry.setAttribute('color',new BufferAttribute(values,3));
    }
    geometry.computeVertexNormals();
    const part = new Mesh(geometry,new MeshStandardMaterial({
      color:mesh.rgb?0xffffff:colors[mesh.kind]??colors.hardware,vertexColors:!!mesh.rgb,
      roughness:.79,metalness:0,flatShading:!model.presentation?.smoothSurface,side:DoubleSide
    }));
    part.name = (kinds[mesh.kind]??'部件')+' '+(root.children.length+1);
    if (mesh.faces) {
      const faceRanges = new Uint32Array(decode(mesh.faces));
      const position = geometry.getAttribute('position').array;
      if (faceRanges.length < 2 || faceRanges.length % 2 ||
          faceRanges[0] !== 0 || (faceRanges.at(-1)+1)*3 !== index.length ||
          faceRanges.some((x,i) => i%2 ? x < faceRanges[i-1] : i>0 && x !== faceRanges[i-1]+1)) {
        throw new Error('CAD 面范围与预览三角面不一致');
      }
      bindCadPart(geometry,{name:part.name,position,index,faceRanges});
    }
    root.add(part);
  }
  return root;
}

async function start() {
  const canvas=byId('scene'), status=byId('status'), partSelect=byId('part'), pickState=byId('pick-state');
  const data=JSON.parse(byId('cad-data').textContent);
  const nextModels=data.trays??[];
  const controls=document.querySelectorAll('[data-camera],#reset,#zoom-in,#zoom-out');
  partSelect.disabled=true;
  controls.forEach(button=>button.disabled=true);
  partSelect.add(new Option(data.parts.assembly.title,'assembly'));
  for (const entry of nextModels) partSelect.add(new Option(entry.title,entry.id));

  const viewer=await createModelViewer(canvas,{edges:true,background:15266030});
  const {stage}=viewer;
  // This AbortController is independent of SDK disposal.
  const events=new AbortController();
  stage.setGridVisible(false);
  stage.setPickMode('part');
  stage.setProjection('orthographic');
  createNavCube(stage,byId('navCube'));
  canvas.dataset.mzViewer='mz-3d-viewer';
  canvas.dataset.renderer=viewer.backend;

  let hoverName='', hoverVersion=0, clickVersion=0, pending=null, picking=false, frames=0;
  function displayPick() {
    const selected=stage.active?.selectedPart;
    const name=selected==null?null:stage.active.parts[selected]?.mesh.name;
    canvas.dataset.selectedPart=selected??'';
    canvas.dataset.hoveredPart=hoverName;
    pickState.textContent=name?'已选中：'+name:hoverName?'悬停：'+hoverName:'';
  }
  function clearHover() {
    hoverVersion++;
    pending=null;
    hoverName='';
    stage.setHoveredSurface(null);
    displayPick();
  }
  async function pickHover() {
    if (picking) return;
    picking=true;
    try {
      while(pending&&!events.signal.aborted) {
        const {x,y}=pending, version=hoverVersion, modelId=stage.active?.id;
        pending=null;
        const hit=modelId&&document.elementFromPoint(x,y)===canvas?await stage.pick(x,y,{inspect:true}).catch(()=>null):null;
        if (version!==hoverVersion||pending||events.signal.aborted||stage.active?.id!==modelId) continue;
        stage.setHoveredSurface(hit);
        hoverName=hit?.mesh.name??'';
        displayPick();
      }
    } finally { picking=false; }
  }
  canvas.addEventListener('pointermove',event=>{
    if (event.buttons||event.pointerType!=='mouse'||!stage.active) return clearHover();
    pending={x:event.clientX,y:event.clientY};
    void pickHover();
  },{signal:events.signal});
  for(const type of ['pointerleave','pointerdown','pointercancel','wheel']) canvas.addEventListener(type,clearHover,{signal:events.signal,passive:true});
  stage.controls.addEventListener('change',clearHover);
  window.addEventListener('blur',clearHover,{signal:events.signal});
  bindCanvasClick(canvas,async event=>{
    const version=++clickVersion, modelId=stage.active?.id;
    if (!modelId) return;
    const hit=await stage.pick(event.clientX,event.clientY,{inspect:true}).catch(()=>null);
    if (version!==clickVersion||events.signal.aborted||stage.active?.id!==modelId) return;
    stage.selectHit(hit);
    displayPick();
  },events.signal);
  canvas.addEventListener('dblclick',()=>{
    if(stage.active?.selectedPart!=null) stage.fitToPart(stage.active.selectedPart);
  },{signal:events.signal});
  stage.onRender=()=>{
    canvas.dataset.frames=String(++frames);
    canvas.dataset.visibleParts=String(stage.active?.root.visible?stage.active.parts.filter(part=>part.mesh.visible).length:0);
    canvas.dataset.displayMode=stage.style;
    canvas.dataset.edgeMeshes=String(stage.active?.edges?.children.length??0);
    canvas.dataset.projection=stage.projectionKind;
    canvas.dataset.camera=[...stage.camera.position.toArray(),stage.camera.zoom].map(x=>x.toFixed(6)).join(',');
    displayPick();
  };

  let activeReview;
  function view(name) {
    const p=activeReview?.presentation;
    const resolved=p?.viewAliases?.[name]??(name==='side'?'right':name);
    const frame=p?.views?.[resolved];
    if(frame?.direction) stage.setViewDirection(frame.direction,false);
    else stage.setStandardView(resolved,false);
    const scale=frame?.zoom;
    if(scale) zoom(scale[canvas.clientWidth>650?0:1]);
    canvas.dataset.view=frame?.id??resolved;
  }
  function refreshCameraButtons(){
    const primary=byId('primary-side'), opposite=byId('opposite-side');
    const alternate=activeReview?.presentation?.viewAliases?.side==='left';
    if(primary)primary.textContent=alternate?'人物侧':'侧面';
    if(opposite)opposite.hidden=!alternate;
  }
  function projection(mode){
    stage.setProjection(mode);
    byId('mz-ortho').setAttribute('aria-pressed',String(mode==='orthographic'));
    byId('mz-perspective').setAttribute('aria-pressed',String(mode==='perspective'));
  }
  byId('mz-ortho').onclick=()=>projection('orthographic');
  byId('mz-perspective').onclick=()=>projection('perspective');
  function style(mode){
    stage.setDisplayStyle(mode).catch(error=>{
      if(error instanceof DOMException&&error.name==='AbortError')return;
      canvas.dataset.styleError=String(error);
      status.textContent='显示模式切换失败，已回到实体模式。';
      void stage.setDisplayStyle('solid');
    });
  }
  const closeMenu=createContextMenu(stage,canvas,{
    fitAll:()=>stage.fitToScene(), fitPart:index=>stage.fitToPart(index),
    hidePart:index=>stage.setPartVisible(index,false), isolatePart:index=>stage.isolatePart(index),
    hideModel:id=>stage.setVisible(id,false), showAll:()=>{stage.showAllParts();stage.selectPart(null);},
    resetView:()=>view('iso'),setStyle:style
  });
  function choose(){
    const entry=nextModels.find(option=>option.id===partSelect.value);
    const model=data.parts[entry?.mesh??'assembly'];
    if(model.meshes.length!==model.nSolids) throw new Error('预览实体数量与 STEP 清单不一致');
    ++clickVersion;
    clearHover();
    viewer.clear();
    const root=makeMesh(model);
    stage.addModel({root,sourceUnit:{label:'毫米',mmPerUnit:1},format:model.previewSource??'step',warnings:[]},model.name);
    stage.setActiveMaterial('original');
    if(stage.style==='edges') style('edges');
    canvas.dataset.draws=String(root.children.length);
    status.textContent=(entry?.title??model.title)+' · '+model.nSolids+' 个实体 · '+model.extent.map(x=>format.format(x)).join(' × ')+' mm';
    const href=document.createElement('a');
    href.href=model.href;
    href.textContent=model.name;
    byId('view-file').replaceChildren(href);
    activeReview=model;
    refreshCameraButtons();
    view('iso');
  }
  function zoom(factor){
    const camera=stage.camera;
    camera.zoom=Math.max(1e-5,Math.min(40,camera.zoom*factor));
    camera.updateProjectionMatrix();
    stage.controls.syncCamera();
    stage.controls.notifyChange();
  }
  for(const button of document.querySelectorAll('[data-camera]')) button.onclick=()=>view(button.dataset.camera);
  byId('reset').onclick=()=>view('iso');
  byId('zoom-in').onclick=()=>zoom(1.2);
  byId('zoom-out').onclick=()=>zoom(1/1.2);
  partSelect.onchange=choose;
  canvas.addEventListener('pointerdown',()=>canvas.focus({preventScroll:true}),{signal:events.signal});
  canvas.addEventListener('keydown',event=>{
    const actions={Escape:()=>{++clickVersion;stage.selectPart(null);clearHover();},Home:()=>view('iso'),
      '+':()=>zoom(1.15),'=':()=>zoom(1.15),'-':()=>zoom(1/1.15),
      ArrowLeft:()=>stage.rotateView(-.12,0),ArrowRight:()=>stage.rotateView(.12,0),
      ArrowUp:()=>stage.rotateView(0,-.12),ArrowDown:()=>stage.rotateView(0,.12)};
    if(!Object.hasOwn(actions,event.key))return;
    actions[event.key]();
    event.preventDefault();
  },{signal:events.signal});
  window.addEventListener('pagehide',event=>{
    if(!event.persisted){events.abort();closeMenu();viewer.dispose();}
  },{signal:events.signal});
  choose();
  partSelect.disabled=false;
  controls.forEach(button=>button.disabled=false);
}
start().catch(()=>{
  const status=byId('status');
  status.dataset.error='true';
  status.textContent='暂时无法显示 3D 模型，仍可查看三视图和 STEP。';
});
