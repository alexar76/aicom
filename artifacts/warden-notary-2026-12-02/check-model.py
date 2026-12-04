"""Verify the contact, clearance, wax and changed stroke in the actual shipped GLB."""
from pathlib import Path
import struct
import json
import hashlib

path=Path(__file__).resolve().parents[3]/'PromoMaterials/warden/notary-2026-12-02/preview/notary/notary.glb'
data=path.read_bytes()
magic,version,total,length,chunk=struct.unpack_from('<4sIII4s',data)
assert (magic,version,total,chunk)==(b'glTF',2,len(data),b'JSON')
doc=json.loads(data[20:20+length]); binary=data[28+length:]
sizes={'SCALAR':1,'VEC3':3,'VEC4':4}
def values(index):
    a=doc['accessors'][index];view=doc['bufferViews'][a['bufferView']]
    assert a['componentType']==5126
    count=sizes[a['type']]; stride=view.get('byteStride',count*4)
    start=view.get('byteOffset',0)+a.get('byteOffset',0)
    return [struct.unpack_from('<'+'f'*count,binary,start+i*stride) for i in range(a['count'])]
def curve(clip,name,kind):
    ch=next(c for c in clip['channels'] if doc['nodes'][c['target']['node']]['name']==name and c['target']['path']==kind)
    return values(clip['samplers'][ch['sampler']]['output'])
clips={a['name']:a for a in doc['animations']}
assert set(clips)=={'Match','Changed'}
summary={}
for name,clip in clips.items():
    press=curve(clip,'Stamp carriage','translation')
    stroke=curve(clip,'Changed stroke','scale')
    wax=curve(clip,'Wax impression','scale')
    arm=curve(clip,'Writing tentacle','weights')
    look=curve(clip,'Notary gaze','rotation')
    assert len(set(look))>2 and max(x[0] for x in arm)>.85
    travel=-min(x[1] for x in press)
    if name=='Match':
        assert abs(travel-.56)<.002 and max(x[0] for x in wax)>.99 and max(x[0] for x in stroke)<.003
    else:
        assert .49<travel<.52 and max(x[0] for x in wax)<.01 and stroke[-1][0]>.999
    summary[name]={'stampTravel':round(travel,3),'waxScaleAtEnd':round(wax[-1][0],3),'armMorphPeak':round(max(x[0] for x in arm),3)}
assert {i['name'] for i in doc['images']} == {'mantle-pigment', 'mantle-flank', 'skin-pigment', 'vellum', 'W iris enamel'}
assert all('bufferView' in i for i in doc['images'])
print(json.dumps({'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data),'embeddedPigmentMaps':len(doc['images']),'clips':summary},indent=2))
