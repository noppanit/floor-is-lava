<h1 align="center">The floor is lava</h1>

<p align="center"><b>See real furniture in your real room, at real size, before you buy it.</b><br>
A skill for Claude Code and other AI agents.</p>

<p align="center">
<a href="https://github.com/noppanit/floor-is-lava/actions/workflows/tests.yml"><img alt="Tests" src="https://github.com/noppanit/floor-is-lava/actions/workflows/tests.yml/badge.svg"></a>
<a href="https://github.com/noppanit/floor-is-lava/actions/workflows/blender.yml"><img alt="Blender" src="https://github.com/noppanit/floor-is-lava/actions/workflows/blender.yml/badge.svg"></a>
<a href="LICENSE"><img alt="License: Apache 2.0" src="https://img.shields.io/github/license/noppanit/floor-is-lava?color=e2572b"></a>
<img alt="Python 3.9 or newer" src="https://img.shields.io/badge/python-3.9+-3a332c">
<img alt="Blender 5 or newer" src="https://img.shields.io/badge/blender-5+-3a332c">
<a href="SKILL.md"><img alt="Instructions under 1,500 tokens" src="https://img.shields.io/badge/instructions-under_1,500_tokens-3a332c"></a>
</p>

![A sofa, round table, rug, lamp and picture in morning light. The room is made up for this project.](examples/demo/demo.jpg)

Tell your agent the size of your room and what you want to put in it. It checks that everything fits, builds each piece at its real
size, renders the room photorealistically, and gives you a page where you can walk around in it.

**Nothing floats. Nothing sinks.** Every piece must stand properly on something before a long render may start.

| It fits | Lava! |
|---|---|
| ![Floor plan where everything fits](examples/demo/plan.svg) | ![Floor plan with the overlapping sofa and table and the blocked door in orange](examples/demo/lava.svg) |
| `SAFE: 6 pieces fit.` | `sofa and coffee-table overlap by 38 cm`<br>`the door in the south wall is blocked` |

## Install

You need Python 3.9 or newer. For pictures you also need [Blender](https://www.blender.org/download/) 5.0 or newer. The fit check and floor plan work without it.

**In Claude Code**, type:

```
/plugin marketplace add noppanit/floor-is-lava
/plugin install floor-is-lava@floor-is-lava
```

**Or copy it by hand**, for Claude Code or any agent that reads `SKILL.md` files:

```bash
git clone https://github.com/noppanit/floor-is-lava ~/.claude/skills/floor-is-lava
```

## What to give it

| You have | What it is used for |
|---|---|
| A tape measure | Everything. This is enough, and the most accurate |
| A LiDAR scan from your phone (`.glb`, `.usdz`, `.obj` or `.ply`) | Finds the walls and their sizes. Check one wall with a tape and it corrects the rest |
| Photos and videos of the room | Colours, style and what is already there. Not sizes |
| A product link, or its size | The furniture |
| The maker's own `.glb` file | The exact shape, with no modelling |

![A scan of the made-up room, straightened and drawn from above on a metre grid](examples/demo/scan.jpg)

Scans, photos and videos stay on your computer, except for what your agent opens to look at. The sheets made from them are kept out of git.

## Use it

Just ask:

> My living room is 5.2 by 4.4 m and 2.6 m high, with a door in one corner. Will a 2.2 m sofa and a 1.6 m sideboard fit? Show me.

> Here is a scan of my living room from my phone, and some photos. The long wall is 5.20 m by tape measure.

> Here is a link to a cabinet I like. Put it next to the window.

> Why does my 3D room look like a video game?

## Or run it yourself

```bash
python3 scripts/lava.py new my-room --size 5.2 4.4 2.6     # width, depth and height in metres
```

| Command | What you get | Needs Blender |
|---|---|---|
| `new` | A folder with a room file to fill in | |
| `scan` | The room's size, plan and walls, from a phone's 3D scan | yes |
| `look` | One sheet of your photos and moments from your videos | yes |
| `plan` | A floor plan, with problems in orange | |
| `check` | What does not fit, in plain words | |
| `models` | Proof that each 3D model has the right size and stands on the floor | yes |
| `preview` | One rough sheet with every camera | yes |
| `stills` | Finished pictures. Carries on where it stopped | yes |
| `walk` | A page with the light baked in | yes |
| `view` | Opens that page on your computer | |

`new`, `scan` and `look` take a folder, and the others a room file. Try them on the demo: `python3 scripts/lava.py plan examples/demo/room.json`

The [room file](references/room-file.md) is a short list of sizes and positions. Furniture is a small Python file made from ready
shapes and materials, or a finished `.glb` file from the maker.

## What is inside

- **[SKILL.md](SKILL.md)**: the steps an agent follows
- **[When it looks fake](references/faults.md)**: what you see, why, and how to fix it
- **[Techniques](references/techniques.md)**: light, materials, shape and camera

It is made to use few tokens. The instructions are short, details load only when a step needs them, and each command prints a line
or two. The state lives in small files, so every step can start in a fresh session. How much this saves has not been measured yet.

## Limits

- Rooms are rectangular, with a flat ceiling. In an open floor plan, pick one part of the scan.
- A scan gives the sizes. The furniture in it is not turned into models.
- iPhone photos (`.heic`) are read on a Mac. Elsewhere, save them as `.jpg` first.
- You cannot move furniture in the walk-through. Change the room file and bake again.
- The walk-through has no live reflections yet, so metal looks painted there. In the finished pictures it is real.
- Colours and light are close, not exact. Sizes are only as good as your tape measure.
- A room file runs the Python models it names. Only render rooms from people you trust.
- The walk-through page loads three.js from the jsDelivr network.

## Contributing

Ideas, faults and new shapes are welcome. Run the tests first; the last two are skipped if you have no Blender:

```bash
python3 tests/test_fit.py && python3 tests/test_cli.py && python3 tests/test_blender.py && python3 tests/test_capture.py
```

[Apache License 2.0](LICENSE)
