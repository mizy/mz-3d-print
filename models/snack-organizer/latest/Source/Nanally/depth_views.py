import bpy,json,sys
from pathlib import Path
from mathutils import Vector
p=Path(sys.argv[sys.argv.index('--')+1]);vs,ts=json.loads((p/'actual_mesh.json').read_text())
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
m=bpy.data.meshes.new('STEP mesh');m.from_pydata(vs,[],ts);m.update()
o=bpy.data.objects.new('Actual exported basket',m);scene.collection.objects.link(o)
mat=bpy.data.materials.new('Measured elevation');mat.use_nodes=True;o.data.materials.append(mat)
nt=mat.node_tree;n=nt.nodes;n.clear()
geo=n.new('ShaderNodeNewGeometry');sep=n.new('ShaderNodeSeparateXYZ');nt.links.new(geo.outputs['Position'],sep.inputs['Vector'])
mul=n.new('ShaderNodeMath');mul.operation='MULTIPLY';calc=n.new('ShaderNodeMath');calc.operation='SUBTRACT'
nt.links.new(mul.outputs[0],calc.inputs[0])
r=n.new('ShaderNodeMapRange')
r.inputs['From Min'].default_value=0;r.inputs['From Max'].default_value=2.2
r.inputs['To Min'].default_value=.14;r.inputs['To Max'].default_value=.90
nt.links.new(calc.outputs[0],r.inputs['Value'])
e=n.new('ShaderNodeEmission');nt.links.new(r.outputs[0],e.inputs[0]);output=n.new('ShaderNodeOutputMaterial');nt.links.new(e.outputs[0],output.inputs['Surface'])
ca=bpy.data.cameras.new('Orthographic');c=bpy.data.objects.new('Orthographic',ca);scene.collection.objects.link(c);scene.camera=c; ca.type='ORTHO';ca.clip_end=1500
scene.render.engine='CYCLES';scene.cycles.samples=4
scene.view_settings.view_transform='Standard'
scene.render.film_transparent=True
for name,loc,tar,axis,sign,base,w,h,scale in [
 ('portrait',(-350,125,35),(0,125,35),'X',-1,49.2,1152,332,256),
 ('paw',(0,-450,35),(0,0,35),'Y',-1,-.8,476,332,106),
 ('vents',(350,125,35),(0,125,35),'X',1,49.2,1152,332,256)]:
 c.location=loc;c.rotation_euler=(Vector(tar)-c.location).to_track_quat('-Z','Y').to_euler()
 nt.links.new(sep.outputs[axis],mul.inputs[0]);mul.inputs[1].default_value=sign;calc.inputs[1].default_value=base
 ca.ortho_scale=scale;scene.render.resolution_x=w;scene.render.resolution_y=h
 scene.render.image_settings.file_format='PNG';scene.render.filepath=str(p/f'depth_{name}.png')
 bpy.ops.render.render(write_still=True)
