"""Run inside Blender with --factory-startup --disable-autoexec; sample the source scene."""
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np


def main(out):
    scene=bpy.context.scene
    cam=scene.camera
    if cam.data.type!="PERSP" or scene.render.use_border or (
        scene.render.resolution_x,scene.render.resolution_y
    )!=(1920,1080):
        raise ValueError("Unexpected registration for the author's RGB frames")
    scene.frame_set(1)
    graph=bpy.context.evaluated_depsgraph_get()
    transform=cam.matrix_world.copy()
    rotation=transform.to_3x3()
    origin=transform.translation
    front=rotation@Vector((0,0,1))
    if front.z<.999999:
        raise ValueError("Expected camera normal to the coin")
    corners=cam.data.view_frame(scene=scene)
    lo_x,hi_x=min(v.x for v in corners),max(v.x for v in corners)
    lo_y,hi_y=min(v.y for v in corners),max(v.y for v in corners)
    width,height=640,360
    z=np.full((height,width),np.nan,np.float32)
    radius=z.copy()
    for iy in range(height):
        y=hi_y-(hi_y-lo_y)*(iy+.5)/height
        for ix in range(width):
            x=lo_x+(hi_x-lo_x)*(ix+.5)/width
            direction=(rotation@Vector((x,y,corners[0].z))).normalized()
            hit,loc,_,_,obj,_=scene.ray_cast(graph,origin,direction)
            if hit and obj.type=="MESH" and not obj.hide_render:
                z[iy,ix]=loc.z
                radius[iy,ix]=(loc.x**2+loc.y**2)**.5
    lights={}
    for f in (1,9,12,18,36,54):
        scene.frame_set(f)
        if cam.matrix_world!=transform:
            raise ValueError("Camera moved between frames")
        active=[o for o in scene.objects if o.type=="LIGHT" and not o.hide_render]
        if len(active)!=1 or active[0].name!=f"Light_{f}":
            raise ValueError("Unexpected animated light")
        lights[str(f)]=list(active[0].matrix_world.translation)
    with out.open("xb") as f:
        np.savez_compressed(f,height_scene=z,radius_scene=radius,
             camera=json.dumps(dict(transform=[list(r) for r in transform],
             frame=[list(v) for v in corners],lights=lights),sort_keys=True))


if __name__=="__main__":
    main(Path(sys.argv[sys.argv.index("--")+1]))
