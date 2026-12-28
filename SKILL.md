---
name: floor-is-lava
description: Put real furniture in a real room at its real size, then make photorealistic pictures and a walk-through of it with Blender and three.js. Use this whenever someone wants to see whether a sofa, table, cabinet, rug, TV or lamp fits their room, shares a product link and asks how it would look at home, wants a room or interior design rendered, gives room measurements, a floor plan, a phone's LiDAR scan, or photos and videos of a room and wants it in 3D, or complains that their 3D room looks fake or that furniture floats, sinks or overlaps, even if they never say "Blender" or "render".
compatibility: Python 3.9+ and Blender 5.0 or newer (tested with 5.3). The walk-through page needs a browser with internet access.
---

# The floor is lava

Real size first, then real light. Every piece must stand properly on something before anything is rendered, because a
wrong size or a floating chair is the costliest mistake there is: you only see it after the long render.

One command runs every step, prints a line or two, and refuses to render a room that does not fit:

```
python3 scripts/lava.py scan path/to/my-room --from scan.glb
python3 scripts/lava.py look path/to/my-room --from photos/ walk.mov
python3 scripts/lava.py new  path/to/my-room --size 5.2 4.4 2.6
python3 scripts/lava.py plan|check|models|preview|stills|walk|view  path/to/my-room/room.json
```

(`scripts/` is in this skill's folder.) `examples/demo/` is a complete small room. Copy its shape instead of starting from nothing.

## Steps

1. **Gather.** Ask what the person has. A LiDAR scan: `scan` finds the walls and draws the plan and each wall on a metre grid, so
   read doors and windows off those. Photos or videos: `look` puts them on one sheet, for style and what is there, never for
   sizes. Neither is needed: a tape measure is enough. [More](references/captures.md)
2. **Measure.** Run `new` once, outside this skill's folder, then fill in `room.json` ([format](references/room-file.md)). Take sizes from the person, a tape measure, a scan or the
   product page, never from a photo by eye. Mark each one `exact` or `estimated`. If the room's width, depth, a doorway or a
   window is missing, ask for all missing numbers in one message.
3. **Check.** `check` takes under a second. It finds pieces that go through walls, overlap, hang in the air, block a door or
   cannot be walked up to. Tell the person what does not fit: that is often the answer they came for, and you may be done.
   `plan` draws the layout from above in an instant, with problems in orange: show that before modelling anything.
4. **Model.** Write one small Python file per piece with a `build(size)` function, using the shapes and materials in
   `scripts/kit.py`, or name the maker's own `.glb` file if the person has one. A piece without a model shows as a plain block, so preview early. Then run `models`, which measures the
   real shapes and catches anything that floats, sinks or is the wrong size.
5. **Preview.** `preview` makes one rough sheet with all cameras. Look at it once, list every fault, fix them together, then
   preview again. If it looks fake, read [faults](references/faults.md).
6. **Render.** `stills` makes the finished pictures. It skips the ones that are up to date, so rerun it after a crash or a change.
7. **Walk.** `walk` bakes the light into a page and `view` serves it. Open it, walk around, and look at every piece from close by.

Stop after the step that answers the question. "Will it fit?" needs step 3, not step 7.

## Spend few tokens

Most of the cost of a long 3D project is not the 3D work: it is rereading an ever longer conversation. So:

- **One step per session** on a big room. The files hold the state. Keep a `status.md` of at most 15 lines beside `room.json`:
  what is done, what the person decided, what is next. A new session needs only that and `room.json`.
- **Do not read logs.** The command prints what matters. If it fails, it prints the error and the log's place.
- **Look at one sheet, not many pictures.** Open a finished picture only to judge something the preview cannot show.
- **Do not wait in a loop.** Start long renders in the background and stop until they finish.
- **Read a reference file only when its step needs it**, and `scripts/studio.py` only to change it.

## Be honest

- Say which sizes are estimated, and that colours and light are close, not exact.
- Ask before removing or replacing something the person owns.
- Photos of a home are private: use them to look at, and do not put them, an address or a location in anything published.
- Model furniture yourself. Do not copy a shop's pictures or 3D files into the project unless their licence allows it.
- `room.json` runs the model files it names as Python, so only render rooms from people you trust.

For lighting, materials or camera work beyond the defaults, see [techniques](references/techniques.md).
