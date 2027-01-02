# Techniques

A toolbox, not a checklist. Use one when it fixes a fault you can point at.

**Already on by default:** path-traced global illumination with bounced light and colour bleeding; a physical sky with a separate
sun; area-soft shadows; bevelled edges; colour, roughness and bump that vary together in real units; energy-conserving Principled
materials with sheen on fabric; AgX film curve; automatic exposure; level camera with lens shift; adaptive sampling and denoising;
colour and light baked apart, so that grain and weave stay sharp; a picture that
sharpens when you stand still; light sharpening of finished pictures.

## Light
- Daylight first. Use the real direction the windows face and the season's sun height; a low sun (15 to 30 degrees) shapes a room best.
- Lamps: 2700 K for living spaces, 3000 K for kitchens. A bulb needs a shade or a size; bare points give hard, false shadows.
- Night needs its own render. Darkening a daytime picture does not work, because the shadows come from the wrong place.
- To switch lights in a baked room, bake each source alone, add them up in the browser, and only then apply the film curve.
  Store the fourth root of the light, or dark corners show bands.

## Materials
- Match the real sample: colour in daylight, then roughness, then pattern size in millimetres.
- Wood grain runs along the length of a board. Fabric needs sheen and a visible weave only from close by.
- Brushed metal: anisotropy. Lacquer and polished wood: clearcoat. Candles, marble and skin: a little subsurface scattering.
- Glass needs thickness, an index of 1.45 to 1.52, and something behind it to see.

## Shape
- Copy how a piece is made: gaps between doors, a plinth, seams, feet set back from the edge.
- Spend triangles where outlines curve, not on flat panels. For the browser, stay under about 600,000 for a whole room.
- Reconstructed or downloaded shapes: line them up with the axes before scaling each axis, or they shear.

## Camera
- Eye height 1.2 to 1.5 m, 24 to 35 mm. Stand back rather than going wider. Depth of field only on details.
- A detail picture needs its own camera: 60 to 90 mm, close enough that the subject fills half the frame, lit from one side.
  Judge sharpness on a piece cut out at full size. A picture made smaller always looks sharp.
- Compare with a real architectural photograph at the same size on the screen, not from memory.

## In the browser
- Bake diffuse light and add reflections live: a mirrored copy for floors, a reflection probe for metal and polish.
- When a baked piece moves, its shadow on the floor must move too. Label the result an estimate until it is baked again.
- Draw only when something changes. Check frame time on the weakest device that matters.
- Mipmaps and anisotropic filtering stop floors from shimmering; compressed textures save memory, not only download time.

## Bigger projects
Build a test scene that stays the same, compare old and new at the same camera and exposure, and keep each stage's result so that a
fix to a late step does not repeat an early one.
