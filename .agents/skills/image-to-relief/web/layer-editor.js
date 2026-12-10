const dimmed=[43,47,53];
const palette = [[38,55,92],[55,78,131],[61,111,157],[51,139,153],[70,159,135],[128,179,124],[206,183,100],[255,213,128]];
const fmt = value => Number(value.toFixed(3));

export function bindLayerEditor(root, apply) {
  const find = id => root.querySelector('#'+id);
  const map=find('layer-map'), ctx=map.getContext('2d');
  const source=find('layer-source'), dest=find('layer-dest'), type=find('layer-tool');
  const status=find('layer-message'), undo=find('layer-undo'), reset=find('layer-reset');
  const save=find('layer-save');
  let width=0,height=0,draft,initial,history=[],key=null,saved,locked=false,stroke=null;

  const point=ev => {
    const bb=map.getBoundingClientRect();
    const x=Math.max(0,Math.min(width-1,Math.floor((ev.clientX-bb.left)*width/bb.width)));
    const y=Math.max(0,Math.min(height-1,Math.floor((ev.clientY-bb.top)*height/bb.height)));
    return y*width+x;
  };
  const dirty=() => !!draft?.some((v,i)=>v!==saved[i]);
  const render=()=>{
    if(!draft)return;
    const image=ctx.createImageData(width,height), focus=Number(source.value);
    const counts=new Uint32Array(8);
    for(let i=0;i<draft.length;i++){
      const v=draft[i], visible=focus<0||focus===v;
      counts[v]++;
      const c=visible?palette[v]:dimmed,k=i*4;
      image.data[k]=c[0]; image.data[k+1]=c[1]; image.data[k+2]=c[2]; image.data[k+3]=255;
    }
    ctx.putImageData(image,0,0);
    root.dataset.draft=dirty()?'changed':'saved';
    root.dataset.used=String(counts.filter(n=>n>0).length);
    undo.disabled=locked||!history.length;
    reset.disabled=locked||!draft.some((n,i)=>n!==initial[i]);
    save.disabled=locked||!dirty();
  };

  const stash=()=>{history.push(draft.slice());if(history.length>20)history.shift();};
  const radius=()=>Math.max(1,Math.round(width*.02));
  const paint=(i,target,filter)=>{
    const cx=i%width,cy=Math.floor(i/width), r=radius();
    for(let y=Math.max(0,cy-r);y<=Math.min(height-1,cy+r);y++)
      for(let x=Math.max(0,cx-r);x<=Math.min(width-1,cx+r);x++)
        if((x-cx)**2+(y-cy)**2<=r**2 && (filter<0||draft[y*width+x]===filter))
          draft[y*width+x]=target;
  };
  source.onchange=render;
  map.onpointerdown=ev=>{
    if(locked||!draft||ev.button!==0)return;
    const i=point(ev), old=draft[i], target=Number(dest.value);
    if(old===target || Number(source.value)>=0&&Number(source.value)!==old)return;
    stash();
    if(type.value==='brush'){
      const filter=Number(source.value);
      stroke={id:ev.pointerId,index:i,target,filter};
      map.setPointerCapture(ev.pointerId);
      paint(i,target,filter);
    }else{
      const queue=new Int32Array(draft.length); let head=0,tail=1;
      queue[0]=i;draft[i]=target;
      const add=j=>{if(draft[j]===old){draft[j]=target;queue[tail++]=j}};
      while(head<tail){
        const j=queue[head++], x=j%width, y=Math.floor(j/width);
        if(x>0)add(j-1);if(x+1<width)add(j+1);
        if(y>0)add(j-width);if(y+1<height)add(j+width);
      }
    }
    status.textContent='未应用，当前 STL 仍是上一版。';
    render();
  };
  map.onpointermove=ev=>{
    if(locked||!stroke||stroke.id!==ev.pointerId||!ev.buttons)return;
    const next=point(ev), last=stroke.index;
    if(last===next)return;
    const x=last%width,y=Math.floor(last/width),dx=next%width-x,dy=Math.floor(next/width)-y;
    const count=Math.max(1,Math.ceil(Math.hypot(dx,dy)/radius()));
    for(let i=1;i<=count;i++)
      paint(Math.round(y+dy*i/count)*width+Math.round(x+dx*i/count),stroke.target,stroke.filter);
    stroke.index=next;render();
  };
  map.onpointerup=map.onpointercancel=map.onlostpointercapture=()=>{stroke=null;};
  undo.onclick=()=>{if(history.length && !locked){draft=history.pop();render();status.textContent=dirty()?'未应用，当前 STL 仍是上一版。':'已恢复到当前 STL。'}};
  reset.onclick=()=>{if(locked||!draft)return;stash();draft=initial.slice();render();status.textContent=dirty()?'已恢复原始分层，应用后才更新 STL。':'已恢复原始分层。'};
  save.onclick=async()=>{
    if(locked||!key||!dirty())return;
    const attempt=key, bytes=draft.slice();
    locked=true;status.textContent='正在生成修订版 STL…';render();
    try {
      const res=await fetch(attempt,{method:'POST',headers:{'X-Relief-Local':'1'},body:bytes});
      const r=await res.json();
      if(attempt!==key)return;
      if(!res.ok)throw Error(r.error);
      key=r.edit;saved=bytes;
      status.textContent='已更新 3D 预览和 STL。';
      await apply(r);
    }catch(e){if(key===attempt)status.textContent=e.message||'应用失败，当前 STL 不变。'}
    finally{if(key===attempt||saved===bytes){locked=false;render()}}
  };
  return {
    clear(){root.hidden=true;root.open=false;key=null;draft=saved=initial=undefined;history=[];locked=false;stroke=null;},
    async load(result, current){
      if(!result.layers||!result.edit)return;
      const response=await fetch(result.layers);
      if(!response.ok)throw Error('无法加载档位图');
      const list=new Uint8Array(await response.arrayBuffer());
      if(!current())return;
      [width,height]=result.grid_xy;
      if(list.length!==width*height||list.some(v=>v>7))throw Error('档位图不完整');
      map.width=width;map.height=height;
      key=result.edit; draft=list;saved=list.slice();initial=list.slice();history=[];
      source.replaceChildren(new Option('全部高度','-1'));
      dest.replaceChildren();
      for(const [i,value] of result.height_levels.heights_mm.entries()){
        const title='第 '+(i+1)+' 档 · '+fmt(value)+' mm';
        source.add(new Option(title,i));dest.add(new Option(title,i));
      }
      dest.value='0';status.textContent='选一个高度查看，或点图改档。';
      root.hidden=false;render();
    }
  };
}
