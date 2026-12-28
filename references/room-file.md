# The room file

All sizes are in metres. Look at the plan from above: **x runs east (right), y runs north (up), z runs up**, and the inside
south-west corner of the floor is `[0, 0]`. These names are only labels: turn them to match the real compass if the sun matters.

## `room`

| Field | Meaning |
|---|---|
| `size` | `[width, depth, height]`, wall to wall and floor to ceiling |
| `floor` | `"oak"`, `"walnut"`, `"pale"`, or a colour such as `"#cfc8bd"` for stone or tile |
| `walls` | paint colour |
| `openings` | windows and doors: `wall` (south, north, west, east), `kind` (window, door), `from` and `to` along the wall, `head` height, and `sill` height for windows. On south and north walls count from the west end; on west and east walls from the south end. |

## `sun`

`azimuth` in degrees clockwise from north (90 = east) and `height` in degrees above the horizon. A negative height means no sun.
Light comes in only through windows that face it.

## `pieces`

| Field | Meaning |
|---|---|
| `id` | its own short name |
| `size` | `[width, depth, height]` before turning |
| `at` | `[x, y]` of the middle of its footprint |
| `turn` | degrees anticlockwise. At 0 the front faces south; at 90 east; at 180 north; at 270 west |
| `on` | `"floor"` (default), `"wall"`, or the `id` of the piece it stands on |
| `hang` | height of the underside, for pieces on a wall |
| `measured` | `"exact"` or `"estimated"`. Required, so nobody mistakes a guess for a measurement |
| `model` | path from the room file's folder, of a Python file (below) or a finished `.glb`. Leave it out for a plain block |
| `light` | for lamps: `at` (from the middle of its foot), `kelvin`, `watts` (LED watts) |
| `under` | ids of pieces this one may tuck under or into, such as chairs under a table |
| `reach` | `false` if nobody needs to walk up to it |

Pieces 3 cm high or less, such as rugs, can be walked over.

## `cameras`

`name`, `from`, `to` and `lens` in mm (24 to 35 suits rooms; below 20 stretches them). The camera stays level and the lens shifts,
as in architectural photography, so walls stay upright. The first camera is also where the walk starts.

`exposure` (in stops, beside `cameras`) replaces the automatic light meter.

## A finished 3D file

A `.glb` is centred, stood on the floor and scaled evenly to the piece's width. If its depth or height is then wrong, `models` says so:
either the written size or the file is wrong. Its front must face south, towards `-y` in Blender. Check that its licence allows your use.

## A model file

```python
from kit import box, cushion, cylinder, lathe, fabric, glow, metal, paint, stone, wood

def build(size):          # the size from the room file
    w, d, h = size
    box("top", (w, d, 0.03), (0, 0, h - 0.03), wood("#6b4226"))      # size, then the middle of the underside
```

The middle of the footprint is `(0, 0)`, the floor is `z = 0`, and the front faces `-y`. Work from `size` so that a corrected
measurement needs no new model. Anything Blender can do is allowed; the helpers are only a short cut.
