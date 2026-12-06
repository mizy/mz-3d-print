"""@entry Blender makes static review renders from the exported CAD tessellation."""
import bpy,json,sys,math
from pathlib import Path
from mathutils import Vector
root=Path(sys.argv[sys.argv.index('--')+1])
verts,tris=json.loads((root/'actual_mesh.json').read_text())
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
mesh=bpy.data.meshes.new("Exported CAD");mesh.from_pydata(verts,[],tris);mesh.update()
bpy.ops.object.empty_add(); origin=bpy.context.object
ob=bpy.data.objects.new("Frieren basket, exported geometry",mesh);bpy.context.collection.objects.link(ob)
for x in mesh.polygons:x.use_smooth=True
mod=ob.modifiers.new('Preserve CAD creases','EDGE_SPLIT')
mod.use_edge_angle=True;mod.split_angle=math.radians(27)

m=bpy.data.materials.new('Matte ivory');m.diffuse_color=(.79,.67,.48,1);m.use_nodes=True
b=m.node_tree.nodes.get('Principled BSDF');b.inputs['Base Color'].default_value=(.77,.69,.51,1);b.inputs['Roughness'].default_value=.67
ob.data.materials.append(m)
bpy.ops.mesh.primitive_plane_add(size=2500,location=(0,125,-.075))
ground=bpy.data.materials.new('Warm neutral');ground.diffuse_color=(.55,.49,.42,1);bpy.context.object.data.materials.append(ground)
def aim(o,at):o.rotation_euler=(Vector(at)-o.location).to_track_quat('-Z','Y').to_euler()
def area(name,power,size,loc,target):
 l=bpy.data.lights.new(name,'AREA');l.energy=power;l.shape='DISK';l.size=size
 o=bpy.data.objects.new(name,l);scene.collection.objects.link(o);o.location=loc;aim(o,target)
area('Soft directional',1.0e6,88,(-95,283,234),(0,110,22))
area('Bounce',.16e6,310,(-85,-220,160),(0,95,30))
area('Top fill',.20e6,300,(155,130,320),(0,125,12))
scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.51,.47,.42,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.30
scene.render.engine='CYCLES';scene.cycles.samples=32;scene.cycles.use_denoising=False
scene.view_settings.view_transform='AgX'
ca=bpy.data.cameras.new('Orthographic review'); c=bpy.data.objects.new('Orthographic review',ca);scene.collection.objects.link(c);scene.camera=c
ca.type='ORTHO';ca.clip_end=1500
views=[
 ('perspective',(-365,-165,191),(0,122,32),309,1260,640),
 ('side',(-350,125,35),(0,125,35),256,1381,411),
 ('front',(0,-450,35),(0,0,35),106,445,329),
 ('top',(0,125,400),(0,125,0),256,940,400)]
for name,loc,target,scale,w,h in views:
 c.location=loc;aim(c,target)
 if name=='top':c.rotation_euler=(0,0,-math.pi/2)
 ca.ortho_scale=scale;scene.render.resolution_x=w;scene.render.resolution_y=h;scene.render.resolution_percentage=100
 scene.render.image_settings.file_format='PNG';scene.render.filepath=str(root/f'actual_{name}.png')
 bpy.ops.render.render(write_still=True)
