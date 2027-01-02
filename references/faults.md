# When it looks fake

Find the biggest fault first. Fix one cause at a time, except in a list from the same preview.

| What you see | Usual cause | Fix |
|---|---|---|
| Looks like a video game | Even lamp light, no daylight | Let the window be the main light. Keep lamps warm and small, as accents |
| Furniture seems to float | No contact shadow, or a gap | Run `models`. Give feet and plinths a real height, not a hover |
| Bright bands or bent light on flat walls | Smooth shading on an unbevelled box | Use flat faces, or a bevel with hardened normals |
| Everything looks like plastic | One roughness everywhere, perfectly even colour | Vary colour, roughness and height together. Wood about 0.4, fabric 0.9 or more, stone 0.2 to 0.3 |
| Cut from cardboard | Perfectly sharp edges | Bevel by 1 to 5 mm. Edges are where light shows a shape |
| Toy or doll's house | Pattern too large, camera too high, lens too wide | Check plank and weave size in mm. Camera 1.2 to 1.5 m, lens 24 to 35 mm |
| Lamp light turns pink or salmon | Film curve with full 2700 K light | Balance the lamp partly towards white, as `studio.py` does |
| Dark room, perfect window | Exposed for the window | Meter the room and let the window go bright |
| Leaning walls | Tilted camera | Keep it level and shift the lens |
| Washed out in the browser | Film curve applied twice | A baked picture already has it: show it unlit with tone mapping off |
| Metal turns black in the browser | Metal is all reflection, and the bake leaves reflections out | Bake it as plain colour, as `walk` does, or give it a live reflection probe |
| Shine that stays put as you walk | Reflections were baked | Bake without glossy light and add reflections live |
| Specks in dark corners | Too few rays, or tiny bright lights | More samples, larger lamps, clamp indirect light |
| Light under the walls | No thickness at the joint | Let the floor and ceiling reach under and over the walls |
| Black or flickering patches where parts meet | Two surfaces in exactly the same place | Make one part a few millimetres smaller |
| Dark rings round flames or bulbs | Too much sharpening after the render | Lower `most` in `crisp`, which limits it |
| A close-up looks soft though it has many pixels | Light from everywhere, so every step is equally bright | Let light come from one side, such as the window with the lamps off. Then bevel the edges, go closer, and check at full size |
| Texture looks smeared in the walk | Colour and light baked into one picture, then denoised | Bake them apart and denoise only the light, as `walk` does |
| Steps of a moulding melt together in the walk | The denoiser works across them | Smooth only along its length, and give each step its own rows of pixels |
| Cushions like bricks | Flat tops, straight seams | Give them a crown, softer corners and a small gap between them |
| Sterile showroom | Nothing is used | Two or three quiet, plausible things. Lived in is not cluttered |

Check from close by and from odd angles too. The planned cameras hide faults that a walk finds at once.
