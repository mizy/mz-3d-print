"""Render an immutable 40 mm board with and without a moving cast shadow."""

import bpy
from mathutils import Vector
from pathlib import Path
import math
import sys
out=Path(sys.argv[sys.argv.index("--")+1]).resolve()
out.mkdir(parents=True,exist_ok=False)
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.engine='CYCLES'
s.cycles.samples=24
s.cycles.use_adaptive_sampling=False
s.cycles.seed=43
s.render.threads_mode='FIXED'
s.render.threads=4
s.view_settings.view_transform='Standard'
s.render.resolution_x=s.render.resolution_y=240
s.render.resolution_percentage=100
s.render.image_settings.color_mode='RGB'
bpy.ops.mesh.primitive_plane_add(size=.048)
board=bpy.context.object
board.name="Same flat board in all frames"
mat=bpy.data.materials.new("Canvas"); mat.diffuse_color=(.35,.44,.39,1);board.data.materials.append(mat)
world=bpy.data.worlds.new('Fill');world.use_nodes=True;s.world=world
world.node_tree.nodes.get('Background').inputs['Strength'].default_value=.2
c=bpy.data.cameras.new("Camera"); c.type='ORTHO';c.ortho_scale=.040;c.clip_start=.001
cam=bpy.data.objects.new("Camera",c);s.collection.objects.link(cam)
cam.location=(0,0,.12); s.camera=cam
l=bpy.data.lights.new("Sun",'SUN');l.angle=math.radians(7);l.energy=1.4
light=bpy.data.objects.new("Sun",l);s.collection.objects.link(light)
light.rotation_euler=Vector((.2,-.45,-.8)).to_track_quat('-Z','Y').to_euler()
bpy.ops.mesh.primitive_plane_add(size=2,location=(0,0,.008))
block=bpy.context.object;block.name="Outside board geometry; camera-invisible light blocker"
block.scale=(.0012,.010,1);block.rotation_euler.z=.45
block.visible_camera=False
for name,x in (("clear",None),("left",-.010),("right",.004)):
 block.hide_render=x is None
 if x is not None: block.location.x=x
 s.render.filepath=str(out/f"{name}.png")
 bpy.ops.render.render(write_still=True)
