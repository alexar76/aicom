"""Build the ARGUS optic, export the animated GLB and render three product views.
blender -b -P model.py -- /path/to/output
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

OUT = Path(sys.argv[sys.argv.index("--") + 1])
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
TAU = math.tau
AXIS = 2.45
N = 160


def metal(name, rgb, metallic, rough, glow=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    for key, value in {"Base Color": (*rgb, 1), "Metallic": metallic,
                       "Roughness": rough, "Emission Color": (*rgb, 1),
                       "Emission Strength": glow}.items():
        b.inputs[key].default_value = value
    return m


graphite = metal("Hard anodised graphite", (.064,.082,.10), .78,.28)
deep = metal("Carbon seals", (.009,.017,.024), .38,.35)
silver = metal("Bead blasted titanium", (.32,.38,.42), .87,.25)
brushed = metal("Machined edge", (.59,.66,.68), .93,.20)
jade = metal("Petrol ceramic", (.022,.17,.17), .68,.25)
mint = metal("Mint phosphor", (.075,.86,.61), .22,.23,1.15)
amber = metal("Safety amber", (.98,.32,.052), .38,.28,.16)
glass = metal("Multicoated optical glass", (.009,.084,.093), .72,.09)
letter = metal("Pad print", (.70,.77,.76), .40,.39)
blade_a = metal("Shutter titanium", (.055,.105,.116), .75,.29)
blade_b = metal("Shutter graphite", (.033,.071,.085), .79,.32)


def mesh(name, verts, faces, mat):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    ob = bpy.data.objects.new(name, data)
    sc.collection.objects.link(ob)
    data.materials.append(mat)
    return ob


def finish(ob, width=.018):
    b = ob.modifiers.new("Machined corner", "BEVEL")
    b.width = width
    b.segments = 3
    ob.modifiers.new("Face normals", "WEIGHTED_NORMAL")
    return ob


def box(name, xyz, size, mat, bevel=.02):
    bpy.ops.mesh.primitive_cube_add(size=1, location=xyz)
    ob = bpy.context.object
    ob.name = name
    ob.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    ob.data.materials.append(mat)
    return finish(ob, bevel)


def barrel(name, profile, mat, smooth=True):
    """Turn a radial cross-section around the front-to-back optical axis."""
    verts = [(r*math.cos(TAU*i/N), y, AXIS+r*math.sin(TAU*i/N))
             for r,y in profile for i in range(N)]
    faces = []
    for row in range(len(profile)):
        next_row = (row+1) % len(profile)
        for i in range(N):
            j = (i+1) % N
            faces.append((row*N+i,row*N+j,next_row*N+j,next_row*N+i))
    obj = mesh(name,verts,faces,mat)
    for f in obj.data.polygons:
        f.use_smooth = smooth
    return obj


def cylinder(name, radius, depth, xyz, mat, sides=32, axis="Y"):
    rot=(math.pi/2,0,0) if axis=="Y" else ((0,math.pi/2,0) if axis=="X" else (0,0,0))
    bpy.ops.mesh.primitive_cylinder_add(vertices=sides,radius=radius,depth=depth,location=xyz,rotation=rot)
    ob=bpy.context.object
    ob.name=name
    ob.data.materials.append(mat)
    return finish(ob, min(depth*.13,radius*.09,.018))


def textplate(string, x,y,z, size, mat, align='LEFT'):
    font = bpy.data.curves.new(string,'FONT')
    font.body=string
    font.align_x=align
    font.size=size
    font.space_character=1.12
    font.extrude=.0009
    ob=bpy.data.objects.new("Marking · "+string,font)
    sc.collection.objects.link(ob)
    ob.location=(x,y,z)
    ob.rotation_euler.x=math.pi/2
    font.materials.append(mat)
    return ob


def prism(name, outline, front, back, mat, bevel=.025):
    n=len(outline)
    verts=[(x,y,z) for y in (front,back) for x,z in outline]
    faces=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
    faces.extend((i,n+i,n+(i+1)%n,(i+1)%n) for i in range(n))
    return finish(mesh(name,verts,faces,mat),bevel)


# A single continuous shield shell with a bored optical tunnel.
shield=[(-1.78,-.32),(-1.78,.53),(-1.20,1.15),(1.15,1.15),(1.78,.64),
        (1.78,-.32),(1.34,-.78),(.48,-1.17),(0,-1.36),(-.98,-.92)]
def edge(a):
    x,z=math.cos(a),math.sin(a)
    for (px,pz),(qx,qz) in zip(shield,shield[1:]+shield[:1]):
        dx,dz=qx-px,qz-pz
        den=x*dz-z*dx
        if abs(den)<1e-8: continue
        r=(px*dz-pz*dx)/den
        t=(px*z-pz*x)/den
        if r>0 and -1e-8<=t<=1+1e-8: return r
    raise ValueError(a)


def shell(name, contours, materials):
    verts=[]
    for typ,scale,y in contours:
        for i in range(N):
            a=TAU*i/N
            r=scale*(edge(a) if typ=='shield' else 1)
            verts.append((r*math.cos(a),y,AXIS+r*math.sin(a)))
    faces=[(row*N+i,row*N+(i+1)%N,((row+1)%len(contours))*N+(i+1)%N,((row+1)%len(contours))*N+i)
           for row in range(len(contours)) for i in range(N)]
    ob=mesh(name,verts,faces,materials[0])
    for m in materials[1:]: ob.data.materials.append(m)
    for f in ob.data.polygons: f.material_index=f.index//N
    return ob

shell("Shield / main casting",[('shield',.94,-.475),('shield',1,-.38),('shield',1,.29),
      ('shield',.94,.39),('circle',.96,.39),('circle',.96,-.475)],
      [silver,graphite,deep,graphite,deep,graphite])
shell("Floating front armour",[('shield',.91,-.61),('shield',.937,-.555),('shield',.937,-.495),
      ('circle',1.015,-.495),('circle',1.015,-.572),('circle',1.05,-.61)],
      [graphite,deep,deep,deep,brushed,graphite])
# Exposed striped radiators can be seen through the gap between the two shields.
for i in range(10):
    y=-.30+i*.088
    shell("Thermal plate %02d"%i,[('shield',.986,y),('shield',.991,y+.012),
          ('shield',.986,y+.035),('shield',.94,y+.035),('shield',.94,y)],
          [silver,graphite,deep,deep,deep])
shell("Rear closure",[('shield',.90,.57),('shield',.92,.61),('shield',.865,.72),
      ('circle',.86,.72),('circle',.86,.57)],[deep,silver,graphite,deep,deep])

# An iris assembly set forward from its shield so the viewer can see its depth.
barrel("Optical collar",[(1.035,-.48),(1.042,-.65),(.99,-.75),(.88,-.75),(.86,-.52)],deep)
barrel("Milled objective bezel",[(.997,-.69),(.987,-.772),(.967,-.795),(.893,-.795),(.880,-.762),(.88,-.69)],brushed)
barrel("Receiver bank",[(.957,-.79),(.95,-.813),(.897,-.813),(.89,-.79)],deep)
barrel("Inner light guide",[(.848,-.73),(.848,-.752),(.832,-.752),(.832,-.73)],mint)
barrel("Blade seat",[(.88,-.73),(.876,-.75),(.795,-.735),(.779,-.68),(.73,-.62)],jade)
# Exactly one hundred detector windows, individually indexed around the receiver.
for i in range(100):
    a=TAU*i/100
    seg=box("Receiver %03d"%(i+1),(.925*math.cos(a),-.819,AXIS+.925*math.sin(a)),
            (.029,.009,.012 if i%5 else .021), mint if i%5==0 else silver,.002)
    seg.rotation_euler.y=-a

# Each lamella pivots on its own eccentric pin. Their shingled outlines form the aperture.
def polar(r,a):return (r*math.cos(a),r*math.sin(a))
blades=[]
for i in range(11):
    ang=TAU*i/11
    outline=[polar(r,ang+offset) for r,offset in
             [(.83,-.27),(.84,.62),(.81,.87),(.58,1.08),(.398,1.26),(.393,.78),(.48,.52),(.66,.11)]]
    x,z=polar(.77,ang)
    ob=prism("Iris lamella %02d"%(i+1),[(u-x,v-z) for u,v in outline],-.006,.006,
             blade_a if i%2 else blade_b,.006)
    ob.location=(x,-.689-(i*.0004),AXIS+z)
    blades.append(ob)
barrel("Shutter backing",[(.81,-.65),(.81,-.672),(.385,-.672),(.385,-.65)],blade_b)
barrel("Objective cell",[(.43,-.65),(.426,-.676),(.392,-.68),(.378,-.65)],deep)
barrel("Lens well",[(.52,-.65),(.49,-.50),(.025,-.46),(.025,-.56)],deep)
bpy.ops.mesh.primitive_uv_sphere_add(segments=80,ring_count=40,location=(0,-.565,AXIS))
lens=bpy.context.object
lens.name="Multicoated objective"
lens.scale=(.412,.116,.412)
lens.data.materials.append(glass)
for f in lens.data.polygons:f.use_smooth=True
# A layered objective has an optically black entrance pupil, a coated reflector
# and a clear convex crown. The studio strip reflections move over the crown.
glass_node=glass.node_tree.nodes.get('Principled BSDF')
glass_node.inputs['Coat Weight'].default_value=.85
glass_node.inputs['Coat Roughness'].default_value=.065
glass_node.inputs['Thin Film Thickness'].default_value=380
glass_node.inputs['Base Color'].default_value=(.014,.21,.23,1)
glass.diffuse_color=(.014,.21,.23,1)
for j,(r,y,mat) in enumerate([(.353,-.634,jade),(.294,-.654,blade_a),(.266,-.659,deep),(.241,-.665,jade)]):
    barrel("Optical element %02d"%j,[(r,y),(r+.006,y),(r+.006,y+.01),(r,y+.01)],mat)
pupil=metal("Light trap",(.002,.012,.018),.28,.13)
bpy.ops.mesh.primitive_uv_sphere_add(segments=64,ring_count=32,location=(0,-.669,AXIS))
stop=bpy.context.object
stop.name="Entrance pupil"
stop.scale=(.174,.022,.174)
stop.data.materials.append(pupil)
for f in stop.data.polygons:f.use_smooth=True
crown=metal("AR coated crown",(.36,.67,.67),.0,.078)
coat=crown.node_tree.nodes.get('Principled BSDF')
coat.inputs['Transmission Weight'].default_value=.97
coat.inputs['IOR'].default_value=1.46
bpy.ops.mesh.primitive_uv_sphere_add(segments=80,ring_count=40,location=(0,-.69,AXIS))
cap=bpy.context.object
cap.name="Crown glass"
cap.scale=(.36,.063,.36)
cap.data.materials.append(crown)
for f in cap.data.polygons:f.use_smooth=True
barrel("Back / gridded intake",[(.89,.59),(.90,.73),(.80,.76),(.77,.60)],deep)
for i in range(-5,6):
    x=i*.137
    height=2*math.sqrt(.78**2-x*x)
    box("Rear intake vane",(x,.69,AXIS),(.048,.1,height),graphite,.014)

# Functional printing occupies the metal cheek plates, clear of the rotating receiver.

textplate("WARDEN",1.14,-.618,AXIS+.19,.093,letter)
textplate("TOOL FIREWALL",1.14,-.618,AXIS+.075,.040,letter)
for i,width in enumerate((.27,.15,.07)):
    box("Signal register",(1.14+width/2,-.62,AXIS-.04-i*.057),(width,.012,.018),
        mint if i==0 else silver,.004)
textplate("ARGUS", -1.54,-.618,AXIS+.10,.108,letter)
textplate("OPTIC / 100", -1.53,-.618,AXIS-.035,.050,letter)
for i in range(3):
    stripe=box("Amber index",(-1.41+i*.072,-.617,AXIS+.27),(.032,.015,.11),amber,.006)
    stripe.rotation_euler.y=.39
for x,z in [(-1.52,.46),(1.52,.46),(-1.45,-.29),(1.45,-.29),(-.93,.91),(.93,.91)]:
    cylinder("Recessed captive screw",.044,.019,(x,-.621,AXIS+z),brushed)
    cylinder("Hex socket",.018,.006,(x,-.634,AXIS+z),deep,6)

# Low, split trunnion cradle with an air gap beneath the shield.
for side in [-1,1]:
    def mirrored(profile):return [(side*x,z) for x,z in profile]
    rail=mirrored([(.52,.38),(.83,.38),(1.58,1.06),(1.85,1.47),
                   (1.85,2.44),(1.65,2.44),(1.62,1.62),(1.40,1.31)])
    prism("Fork / left" if side<0 else "Fork / right",rail,-.05,.32,graphite,.060)
    for radius,depth,x,mat in [(.30,.19,1.80,deep),(.235,.08,1.92,silver),(.18,.085,1.96,graphite),(.068,.095,1.99,deep)]:
        cylinder("Gimbal bearing",radius,depth,(side*x,.10,2.41),mat,64,'X')
    box("Elastomer isolator",(side*.65,.10,.27),(.48,.57,.20),deep,.06)
prism("Bench shoe",[(-1.15,.10),(1.15,.10),(1.15,.23),(.88,.37),(-.88,.37),(-1.15,.23)],
      -.40,.57,graphite,.065)
box("Foot / shadow line",(0,.06,.08),(2.14,.86,.10),deep,.035)
textplate("A R G U S",-.58,-.406,.173,.087,letter)
box("Ready lamp",(.77,-.410,.20),(.17,.015,.021),mint,.006)

# Convert solid text for clients that only support glTF triangles.
bpy.ops.object.select_all(action='DESELECT')
for ob in list(sc.objects):
    if ob.type=='FONT':
        ob.select_set(True)
        bpy.context.view_layer.objects.active=ob
        bpy.ops.object.convert(target='MESH')
        bpy.ops.object.select_all(action='DESELECT')

# Animate the mechanism on one shared timeline; the world and presentation rig stay out of the GLB.
sc.frame_start=1
sc.frame_end=97
sc.render.fps=24
for ob in blades:
    for frame,angle in [(1,0),(20,0),(43,-.18),(54,-.18),(83,0),(97,0)]:
        ob.rotation_euler.y=angle
        ob.keyframe_insert(data_path='rotation_euler',frame=frame)
sc.frame_set(1)
bpy.ops.export_scene.gltf(filepath=str(OUT/'argus.glb'),export_format='GLB',export_animations=True,
                          export_animation_mode='ACTIVE_ACTIONS',export_merge_animation='ACTION',
                          export_frame_range=True)
# Combine per-leaf actions into a single portable clip.
import json,struct
path=OUT/'argus.glb'
binary=path.read_bytes()
size=struct.unpack_from('<I',binary,12)[0]
doc=json.loads(binary[20:20+size])
clip={"name":"Aperture cycle","channels":[],"samplers":[]}
for action in doc.pop('animations'):
    off=len(clip['samplers'])
    clip['samplers'].extend(action['samplers'])
    for ch in action['channels']:
        ch['sampler']+=off
        clip['channels'].append(ch)
doc['animations']=[clip]
payload=json.dumps(doc,separators=(',',':')).encode()
payload+=b' '*(-len(payload)%4)
tail=binary[20+size:]
path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,20+len(payload)+len(tail),len(payload),b'JSON')+payload+tail)

def aim(ob,at):ob.rotation_euler=(Vector(at)-ob.location).to_track_quat('-Z','Y').to_euler()
world=bpy.data.worlds.new("Grey studio")
sc.world=world
world.use_nodes=True
world.node_tree.nodes['Background'].inputs[0].default_value=(.24,.32,.35,1)
world.node_tree.nodes['Background'].inputs[1].default_value=.36
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,.022))
bpy.context.object.data.materials.append(metal('Petrol sweep',(.020,.036,.044),.16,.43))
def soft(name,pos,power,dimensions,color,target):
    bpy.ops.object.light_add(type='AREA',location=pos)
    ob=bpy.context.object
    ob.name=name
    ob.data.energy=power
    ob.data.shape='RECTANGLE'
    ob.data.size,ob.data.size_y=dimensions
    ob.data.color=color
    aim(ob,target)
soft('Silk / left',(-4.3,-4.7,7.8),880,(4.5,4.0),(.84,.94,1),(0,0,2.6))
soft('Strip / edge',(2.7,1.8,5.5),780,(.7,4.8),(.46,1,.85),(0,0,2.3))
soft('Clamshell / right',(4,-4,3.8),430,(3.0,.95),(1,.81,.62),(0,0,2.5))
soft('Horizon / rear',(-3,4,4.5),800,(4,2),(.46,.69,.79),(0,0,1.2))
soft('Lens catch',(-1.8,-6.5,4.0),125,(.60,2.6),(.72,.98,1),(0,0,AXIS))
bpy.ops.object.camera_add()
cam=bpy.context.object
sc.camera=cam
cam.data.type='ORTHO'
sc.render.engine='CYCLES'
sc.cycles.samples=32
sc.cycles.use_denoising=True
sc.render.resolution_x=850
sc.render.resolution_y=920
sc.render.resolution_percentage=100
for name,pos,target,scale in [
    ('dispatch',(4.2,-11.5,5.1),(0,0,1.87),4.90),
    ('tickets',(-1.7,-9,3.55),(0,-.45,AXIS),3.00),
    ('clockout',(6.0,7.0,4.8),(0,0,1.92),4.95)]:
    cam.location=pos
    cam.data.ortho_scale=scale
    aim(cam,target)
    if name=='dispatch':bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'argus.blend'))
    sc.render.filepath=str(OUT/(name+'.png'))
    bpy.ops.render.render(write_still=True)
