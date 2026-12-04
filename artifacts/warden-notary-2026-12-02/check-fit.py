"""Check intersections after a fresh Blender import of the exported local GLB."""
from pathlib import Path
import sys
import bpy
import bmesh
from mathutils.bvhtree import BVHTree

path = Path(sys.argv[sys.argv.index('--') + 1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(path), merge_vertices=True)

def tree(name):
    obj = bpy.data.objects[name].evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = obj.to_mesh()
    verts = [obj.matrix_world @ vertex.co for vertex in mesh.vertices]
    faces = [list(face.vertices) for face in mesh.polygons]
    result = BVHTree.FromPolygons(verts, faces)
    obj.to_mesh_clear()
    return result

def one_piece(name):
    bm = bmesh.new()
    bm.from_mesh(bpy.data.objects[name].data)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=.00008)
    seen = set()
    todo = [next(iter(bm.verts))]
    while todo:
        vertex = todo.pop()
        if vertex not in seen:
            seen.add(vertex)
            todo.extend(edge.other_vert(vertex) for edge in vertex.link_edges)
    assert len(seen) == len(bm.verts), name
    bm.free()

coat = tree('Tailored frock and waistcoat')
for name in ['Mantle and four planted arms', 'Examining arm']:
    one_piece(name)
    assert not coat.overlap(tree(name)), name

keys = bpy.data.objects['Writing tentacle'].data.shape_keys
keys.animation_data_clear()
carriage = bpy.data.objects['Stamp carriage']
carriage.animation_data_clear()
for step in range(25):
    w = step / 24
    keys.key_blocks[1].value = w
    carriage.location.z = -.56 * w
    bpy.context.view_layer.update()
    arm = tree('Writing tentacle')
    assert not coat.overlap(arm), ('sleeve', w)
    assert arm.overlap(tree('Brass seal die')), ('grip', w)

face = tree('Cranium and cheek mass')
for side in ('Near', 'Far'):
    pad = tree(side+' nose pad')
    rim = tree(side+' rolled spectacle rim')
    support = tree(side+' pad arm')
    assert face.overlap(pad), ('face contact', side)
    assert pad.overlap(support) and support.overlap(rim), ('pad attachment', side)
    assert rim.overlap(tree(side+' fitted lens')), ('lens seating', side)
print('FIT OK: two one-piece sculpts, clear cloth at 25 poses, die contact, both pads and lenses seated.')

# Compare the actual exported collar and piping against the moving head in its
# own coordinates. This reuses the head BVHs across every frame of both takes.
def geometry(obj, matrix):
    return ([matrix @ vertex.co for vertex in obj.data.vertices],
            [tuple(poly.vertices) for poly in obj.data.polygons])

gaze = bpy.data.objects['Notary gaze']
rest_inverse = gaze.matrix_world.inverted()
head_shapes = {obj.name: BVHTree.FromPolygons(*geometry(obj, rest_inverse @ obj.matrix_world))
               for obj in gaze.children if obj.type == 'MESH'}
collar_shapes = {}
for name in ('Turned ivory stand collar', 'Gilt collar edge',
             'Near folded collar leaf', 'Far folded collar leaf'):
    obj = bpy.data.objects[name]
    collar_shapes[name] = geometry(obj, obj.matrix_world)
    assert not tree(name).overlap(tree('Mantle and four planted arms')), ('collar and body', name)

stand = tree('Turned ivory stand collar')
assert stand.overlap(coat), 'The stand must meet the frock at its neckline'
for name in ('Near folded collar leaf', 'Far folded collar leaf'):
    assert stand.overlap(tree(name)), ('loose collar leaf', name)

animation = gaze.animation_data
animation.action = None
takes = {track.name: track for track in animation.nla_tracks}
assert {'Match', 'Changed'} <= takes.keys()
checked = set()
for take in ('Match', 'Changed'):
    track = takes[take]
    track.mute = False
    strip = track.strips[0]
    for frame in range(int(strip.frame_start), int(strip.frame_end) + 1):
        bpy.context.scene.frame_set(frame)
        inverse = gaze.matrix_world.inverted()
        transform = tuple(value for row in inverse for value in row)
        if transform in checked:
            continue
        checked.add(transform)
        for name,(verts,faces) in collar_shapes.items():
            cloth = BVHTree.FromPolygons([inverse @ v for v in verts], faces)
            for part, shape in head_shapes.items():
                assert not cloth.overlap(shape), (take, frame, name, part)
    track.mute = True
assert len(checked) > 20, 'Expected moving head poses'
print('COLLAR OK: collar and braid clear the body and all head meshes throughout both takes.')
