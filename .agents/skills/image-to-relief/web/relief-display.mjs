/* Inspection uses an in-memory mesh; the downloadable STL is never modified. */
import {BufferAttribute, BufferGeometry, DoubleSide, LineBasicMaterial, LineLoop, MeshBasicNodeMaterial} from 'three/webgpu';
import {color, float, mix, normalLocal, positionLocal, uniform, smoothstep, vec3} from 'three/tsl';

const attached = new WeakMap();

function makeFootprintOutline(geometry) {
  const p = geometry.getAttribute('position'), n = geometry.getAttribute('normal');
  const {min,max} = geometry.boundingBox;
  const sx = max.x-min.x, sy = max.y-min.y;
  const rim = new Map();
  for (let i=0; i<p.count; i++) {
    if (n.getZ(i) <= .01) continue;
    const x=p.getX(i), y=p.getY(i), z=p.getZ(i);
    let walk;
    if (y === min.y) walk=x-min.x;
    else if (x === max.x) walk=sx+y-min.y;
    else if (y === max.y) walk=sx+sy+max.x-x;
    else if (x === min.x) walk=2*sx+sy+max.y-y;
    if (walk !== undefined && (!rim.has(walk) || z > rim.get(walk)[2])) rim.set(walk,[x,y,z+.002]);
  }
  const outlineGeom = new BufferGeometry().setAttribute('position',new BufferAttribute(
    new Float32Array(Array.from(rim).sort((a,b)=>a[0]-b[0]).flatMap(([,p])=>p)),3));
  return new LineLoop(outlineGeom,new LineBasicMaterial({color:0x36503e,toneMapped:false}));
}
function niceStep(span) {
  const raw = Math.max(span, .006) / 8;
  const factor = 10 ** Math.floor(Math.log10(raw));
  return ([1, 2, 5, 10].find(x => x * factor >= raw) ?? 10) * factor;
}

export function prepareReliefInspection(viewer, referenceMm, baseMm, pitchMm) {
  const handle = viewer.stage.active;
  if (!handle || handle.appearance.surfaces.length !== 1) throw Error('预期一个浮雕 STL 实体');
  const surface = handle.appearance.surfaces[0];
  const positions = surface.mesh.geometry.getAttribute('position');
  const normals = surface.mesh.geometry.getAttribute('normal');
  let zMin = Infinity, zMax = -Infinity;
  for (let i = 0; i < positions.count; i++) {
    if (normals.getZ(i) > 0.01) {
      const z = positions.getZ(i);
      zMin = Math.min(zMin,z); zMax = Math.max(zMax,z);
    }
  }
  if (!Number.isFinite(zMin) || !Number.isFinite(zMax) || !Number.isFinite(referenceMm)) {
    throw Error('找不到模型的浮雕面高度');
  }
  const lo = zMin-referenceMm, hi = zMax-referenceMm;
  const span = zMax-zMin;
  const step = uniform(pitchMm > 0 ? pitchMm : niceStep(span));
  const exaggeration = uniform(1);
  const anchor = Number.isFinite(baseMm) ? baseMm : zMin;
  const height = positionLocal.z.sub(anchor).div(exaggeration).add(anchor-referenceMm);
  const x = height.sub(lo).div(Math.max(.000001,span)).clamp(0,1);
  const t = span <= .000001 ? float(.5) : x;
  const ramp = mix(mix(color(0x173a69),color(0x4ba9a0),t.mul(2).clamp(0,1)),
                   color(0xffcf6c),t.mul(2).sub(1).clamp(0,1));
  const top = normalLocal.z.greaterThan(.000001);
  const sides = color(0x8c918c);
  const depth = new MeshBasicNodeMaterial({side: DoubleSide, toneMapped:false});
  depth.colorNode = top.select(ramp,sides);
  // For the eight-level field, trace the boundary between neighboring plateaus.
  const h = height.sub(pitchMm > 0 ? anchor-referenceMm : 0).div(step).sub(pitchMm > 0 ? .5 : 0);
  const band = h.fract();
  const distance = band.min(float(1).sub(band));
  const pixel = h.fwidth();
  const ink = float(1).sub(smoothstep(pixel.mul(.42).min(.22),pixel.mul(1.45).min(.47).max(.0002),distance))
     .mul(smoothstep(.00002,.00014,pixel))
     .mul(float(1).sub(smoothstep(.31,.70,pixel)));
  const contour = new MeshBasicNodeMaterial({side: DoubleSide, toneMapped:false});
  contour.colorNode = top.select(mix(color(0xf3ead1),color(0x36503e),ink),sides);
  const lightSign = uniform(1);
  const light = vec3(lightSign.mul(.78),lightSign.mul(.48),.42).normalize();
  const lambert = normalLocal.dot(light).max(0);
  const lit = new MeshBasicNodeMaterial({side: DoubleSide, toneMapped:false});
  lit.colorNode = top.select(mix(color(0x6e766e),color(0xf3e7c8),lambert),sides);
  const outline = makeFootprintOutline(surface.mesh.geometry);
  outline.visible = false;
  surface.mesh.add(outline);
  const state = {handle,surface,original:surface.material,depth,contour,lit,outline,lightSign,step,lo,hi,referenceMm,exaggeration,anchor};
  attached.set(viewer,state);
  return {lo,hi,step:step.value,referenceMm};
}

export function setReliefHeightScale(viewer, factor) {
  const s = attached.get(viewer);
  if (!s || viewer.stage.active !== s.handle || ![1,2,4,8].includes(factor)) return;
  if (s.exaggeration.value === factor) return;
  const g = s.surface.mesh.geometry;
  const p = g.getAttribute('position'), n = g.getAttribute('normal');
  const rim = s.outline.geometry.getAttribute('position');
  // Restore from the immutable imported values each time, not from the prior preview.
  s.originalZ ??= Float32Array.from({length:p.count}, (_,i) => p.getZ(i));
  s.originalNormals ??= n.array.slice();
  s.originalRim ??= Float32Array.from({length:rim.count}, (_,i) => rim.getZ(i));
  const z = h => h <= s.anchor + .000001 ? h : s.anchor + (h - s.anchor)*factor;
  for (let i=0; i<p.count; i++) {
    p.setZ(i,z(s.originalZ[i]));
    const x=s.originalNormals[3*i], y=s.originalNormals[3*i+1], rawZ=s.originalNormals[3*i+2];
    const nz=rawZ > 0 ? rawZ/factor : rawZ;
    const k=factor === 1 ? 1 : Math.hypot(x,y,nz) || 1;
    n.setXYZ(i,x/k,y/k,nz/k);
  }
  for (let i=0; i<rim.count; i++) rim.setZ(i,z(s.originalRim[i]-.002)+.002);
  p.needsUpdate = n.needsUpdate = rim.needsUpdate = true;
  g.computeBoundingBox();
  g.computeBoundingSphere();
  s.outline.geometry.computeBoundingSphere();
  s.handle.box.setFromObject(s.handle.root);
  s.exaggeration.value = factor;
}

export async function reliefMode(viewer, mode, stepMm, lightSign=1) {
  const s = attached.get(viewer);
  if (!s || viewer.stage.active !== s.handle) throw Error('没有已加载的浮雕');
  if (Number.isFinite(stepMm) && stepMm > 0) s.step.value = stepMm;
  s.lightSign.value = lightSign < 0 ? -1 : 1;
  s.outline.visible = mode === 'contour';
  const material = mode === 'height' ? s.depth : mode === 'contour' ? s.contour : mode === 'solid' ? s.lit : s.original;
  s.surface.material = material;
  // Stage records the imported surface to restore it for each display mode.
  s.handle.appearance.applied = null;
  viewer.stage.setActiveMaterial(material === s.original ? 'gray' : 'original');
  await viewer.stage.setDisplayStyle(mode === 'wireframe' ? 'wireframe' : 'solid');
}

export function releaseReliefInspection(viewer) {
  const s = attached.get(viewer);
  if (!s) return;
  if (viewer.stage.active === s.handle) {
    s.surface.material = s.original;
    s.handle.appearance.applied = null;
    viewer.stage.setActiveMaterial('gray');
  }
  s.outline.removeFromParent(); s.outline.geometry.dispose(); s.outline.material.dispose();
  s.depth.dispose(); s.contour.dispose(); s.lit.dispose(); attached.delete(viewer);
}
