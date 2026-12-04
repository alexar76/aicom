"""Render a four-second loop. Open argus.blend, then pass the frames directory after --."""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

scene = bpy.context.scene
scene.cycles.samples = 8
scene.render.resolution_x = 510
scene.render.resolution_y = 552
scene.render.resolution_percentage = 100
folder = Path(sys.argv[sys.argv.index('--') + 1])
folder.mkdir(parents=True, exist_ok=True)
camera = scene.camera
target = Vector((0, 0, 1.87))
for i in range(48):
    scene.frame_set(1 + 2*i)
    angle = .335 + .115*math.sin(math.tau*i/48)
    camera.location = (12*math.sin(angle), -12*math.cos(angle), 5.1)
    camera.rotation_euler = (target - camera.location).to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = str(folder / f'{i:03}.png')
    bpy.ops.render.render(write_still=True)
