# The WARDEN Notary

[Rotate the local figure](http://127.0.0.1:48296/notary/). The public WARDEN homepage was restored on 2 December. The new scene is a local preview. A drag orbits the model. Pinch or scroll to zoom. The focused canvas also accepts arrow keys, +, − and Home. Choose either imprint to see the Notary stamp the document or withhold the seal. The model and promotional comparison use English. The controls and feedback follow the WARDEN language selector in English, Russian, Spanish, French and Chinese.

The sculpt follows the fourth character concept. Its portrait camera registers the crest, eyes, pince-nez, raised sample and stamp to the three-quarter reference. The back is an interpretation. All visible volumes are geometry. Pigment samples reproduce the mantle and skin surfaces, and the editable Blender file includes the studio lights and both takes. The rear arms and their mantle form one sculpt. The lined jacket has real armholes, and the optical bridge rests on paired nose pads. The compiled Three.js viewer uses the same release as PingBlip MemeForge.

The [complete local collection](../../../PromoMaterials/warden/notary-2026-12-02/README.md) holds the editable releases, production artwork and browser viewer.

## Rebuild

From the repository root with Blender 5.2.1, the installed MemeForge dependencies and Python with Pillow, NumPy and SciPy:

```sh
blender -b --python-exit-code 1 -P warden/scripts/notary/sculpt.py -- /tmp/warden-notary-render
cp /tmp/warden-notary-render/notary.glb ../PromoMaterials/warden/notary-2026-12-02/preview/notary/notary.glb
python3 warden/scripts/notary/contact_shadow.py ../PromoMaterials/warden/notary-2026-12-02/preview/notary/notary.glb ../PromoMaterials/warden/notary-2026-12-02/preview/notary/contact.png
node warden/scripts/notary/build-viewer.cjs
python3 artifacts/warden-notary-2026-12-02/check-model.py
blender -b --python-exit-code 1 -P artifacts/warden-notary-2026-12-02/check-fit.py -- ../PromoMaterials/warden/notary-2026-12-02/preview/notary/notary.glb
# Start python3 ../PromoMaterials/warden/notary-2026-12-02/serve.py in another terminal.
node artifacts/warden-notary-2026-12-02/check-scene.cjs
```

The Blender build reads the included pigments. To re-extract them from the original, run `python3 warden/scripts/notary/reference_materials.py CONCEPT_PNG warden/scripts/notary/pigments`. The output directory contains the editable .blend, exported .glb and portrait render. The studio portrait is taken at frame 48 as the die lifts.

The upright collar is stitched at the neckline and opens into two pointed leaves. The fit check imports the exported GLB into a clean scene and checks the neckline seam, the leaf attachments and head clearance in both takes. It verifies connectivity of the lower mantle and gripping arm, clothing clearance and contact with the brass die at 25 pressing positions, and physical contact between each nose pad, frame and lens.

[GLB checks and digest](model.json) · [Fit check](check-fit.py) · [Browser gesture, language and playback checks](browser.json)
