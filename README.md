# The floor is lava

A skill for AI coding agents such as Claude Code. Give it your room's measurements and a piece of furniture. It checks that the
furniture fits, builds it at real size, and renders the room photorealistically. You can also walk through it in your browser.

**Nothing floats. Nothing sinks.** Every piece must stand properly on something before a long render is allowed to start.

![The demo room, made up for this project](examples/demo/demo.jpg)

## Install

You need Python 3.9 or newer and [Blender](https://www.blender.org/download/) 5.0 or newer. It was made and tested with Blender 5.3 on an Apple silicon Mac.

```bash
git clone https://github.com/noppanit/floor-is-lava ~/.claude/skills/floor-is-lava
```

Then ask your agent something like: *"My living room is 5.2 by 4.4 m with a 2.6 m wide window on the east wall. Will a 2.2 m sofa and
a 1.6 m sideboard fit? Show me."*

## Try it without an agent

```bash
python3 scripts/lava.py check   examples/demo/room.json   # does it all fit? under a second, no Blender
python3 scripts/lava.py preview examples/demo/room.json   # one rough sheet with every camera
python3 scripts/lava.py stills  examples/demo/room.json   # finished pictures
python3 scripts/lava.py walk    examples/demo/room.json   # bake the light into a page
python3 scripts/lava.py view    examples/demo/room.json   # and walk around in it
```

When something is wrong, it says so in plain words:

```
LAVA! Fix the room file before rendering:
- sofa goes 30 cm through a wall
- the door in the south wall is blocked or cannot be reached: a person needs 60 cm
```

## Made to use few tokens

It came out of a long project in which almost all tokens went on rereading a growing conversation, not on the 3D work. So the
instructions are short, details load only when needed, one command does each step and prints a line or two, and the project's
state lives in small files, so every step can start in a fresh session. How much this saves has not been measured yet.

## Limits

- Rooms are rectangular, with a flat ceiling.
- You cannot move furniture in the walk-through. Change the room file and bake again.
- Baked rooms have no live reflections yet, so metal looks painted in the walk-through. In the finished pictures it is real.
- Colours and light are close, not exact. Sizes are only as good as your tape measure.
- A room file runs the model files it names as Python code. Only render rooms from people you trust.
- The walk-through page loads three.js from the jsDelivr network.

## Tests

```bash
python3 tests/test_fit.py
```

Licensed under the [Apache License 2.0](LICENSE).
