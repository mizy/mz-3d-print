"""Independent render of an exact-height four-way 2.5D calibration board in Blender."""
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

OUT=Path(sys.argv[sys.argv.index('--')+1])
N=201
SIDE=40.0
BASE=1.6
AX=np.linspace(-20,20,N,dtype=np.float32)


def fields(x,y):
    # Four translated copies, same centerline and cross section. Blender y is up.
    centers=[(-10,10),(10,10),(-10,-10),(10,-10)]
    a=np.zeros_like(x,dtype=np.float32)
    z=np.zeros_like(x,dtype=np.float32)
    mask=np.zeros_like(x,dtype=np.uint8)
    for j,(ox,oy) in enumerate(centers):
        u,v=x-ox,y-oy
        distance=np.hypot(abs(u)-np.minimum(abs(u),5.7),v-(1.55*np.sin(u*.39)+.27*np.sin(u*.97)))
        t=np.clip(distance/.92,0,1)
        shape=.5+.5*np.cos(t*np.pi)
        if j%2: a += .53*shape
        if j>=2: z -= .26*shape
        mask[(shape>.60) & (abs(u)<5)]=j+1
    return z,a,mask


def run():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.device='CPU'; sc.cycles.samples=12
    sc.cycles.use_denoising=False
    sc.render.threads_mode='FIXED'; sc.render.threads=4
    sc.view_settings.view_transform='Standard'
    sc.render.resolution_x=sc.render.resolution_y=240
    sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    xx,yy=np.meshgrid(AX,AX)
    z,ink,_=fields(xx,yy)
    # Work in SI units while labels are kept in millimetres.
    v=np.stack((xx,yy,z+BASE),-1).reshape(-1,3)/1000
    q=np.arange(N*N).reshape(N,N)
    faces=np.stack([q[:-1,:-1],q[:-1,1:],q[1:,1:],q[1:,:-1]],-1).reshape(-1,4)
    mesh=bpy.data.meshes.new('Exact millimetre calibration surface')
    mesh.from_pydata(v.tolist(),[],faces.tolist()); mesh.update()
    obj=bpy.data.objects.new('2x2 truth board',mesh); sc.collection.objects.link(obj)
    attr=mesh.color_attributes.new(name='Albedo',type='FLOAT_COLOR',domain='POINT')
    c=np.asarray([.47,.60,.51],np.float32)*(1-ink.ravel())[:,None]
    attr.data.foreach_set('color',np.c_[c,np.ones(len(c),np.float32)].ravel())
    mat=bpy.data.materials.new('Matte controlled ink')
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    color=nodes.new('ShaderNodeVertexColor');color.layer_name='Albedo'
    sh=nodes.get('Principled BSDF'); sh.inputs['Roughness'].default_value=.82
    sh.inputs['Specular IOR Level'].default_value=.15
    mat.node_tree.links.new(color.outputs['Color'],sh.inputs['Base Color'])
    mesh.materials.append(mat)
    for poly in mesh.polygons: poly.use_smooth=True
    sc.world=bpy.data.worlds.new('Nondirectional fill')
    sc.world.use_nodes=True
    sc.world.node_tree.nodes.get('Background').inputs['Strength'].default_value=.20
    cam=bpy.data.cameras.new('Orthographic')
    cam.type='ORTHO'; cam.ortho_scale=SIDE/1000; cam.clip_start=.001
    camera=bpy.data.objects.new('Locked camera',cam); sc.collection.objects.link(camera)
    camera.location=(0,0,.12); sc.camera=camera
    sun=bpy.data.lights.new('Matched opposed lights','SUN')
    sun.energy=1.25; sun.angle=math.radians(4)
    src=bpy.data.objects.new('Opposed light',sun);sc.collection.objects.link(src)
    # 14° in the image lies in the held-out azimuth sector.
    angle=math.radians(14); elev=.52
    for sign,name in [(1,'first'),(-1,'opposite')]:
        vec=Vector((sign*math.cos(angle)*math.cos(elev),-sign*math.sin(angle)*math.cos(elev),math.sin(elev)))
        src.rotation_euler=(-vec).to_track_quat('-Z','Y').to_euler()
        sc.render.filepath=str(OUT/f'{name}.png')
        bpy.ops.render.render(write_still=True)
    px=(np.arange(240,dtype=np.float32)+.5)*SIDE/240-SIDE/2
    x,y=np.meshgrid(px,-px)
    z,ink,mask=fields(x,y)
    np.savez_compressed(OUT/'truth.npz',detail_mm=z,focus_labels=mask,
                        first_light_deg=14.,board_width_mm=SIDE,nominal_base_mm=BASE)
    # Store the exact sampled board so the test can be printed later if wanted.
    stl(root=OUT,surface=z)


def stl(root,surface):
    # Mesh export is a separate geometric verification step; not used as input.
    axes=(np.arange(surface.shape[0],dtype=np.float32)+.5)*SIDE/surface.shape[0]-SIDE/2
    np.savez_compressed(root/'surface-grid.npz',axis_mm=axes,z_mm=BASE+surface)


if __name__=='__main__':
    run()
