# Scans, photos and videos

## A scan

Any phone app that exports a **mesh** works (`.glb`, `.usdz`, `.obj`, `.ply`). A Gaussian splat or a cloud of points does not.

```
lava.py scan my-room --from scan.glb
lava.py scan my-room --from scan.glb --part 0 5.2 0 4.4 --tape-width 5.20
```

It turns the room straight, puts the room's corner at 0, 0 and writes to `my-room/out/`:

- `scan-plan.png`: the whole scan from above, cut below the ceiling, on a metre grid. With `--part`, that room alone is in `scan-part.png`
- `scan-walls.png`: the four walls as seen from inside. The numbers count the same way as `from` and `to` in the room file, so
  read doors and windows straight off them: left, right, bottom and top
- `scan.json`: the size, and other large upright surfaces, which may be inner walls or tall furniture

Then:

1. **Look at the plan first.** An open floor or a hallway makes the box larger than the room. Give the part you want with
   `--part left right bottom top`, read off the grid. Within 20 cm of a real wall is close enough: it uses the wall it found.
   A line that starts with `CHECK` means a fainter surface lies further out. That may be the real wall, mostly hidden by glass or
   furniture: look for it on the plan, and choose it with `--part`. The numbers always come from `scan-plan.png`, not `scan-part.png`. The plan's `--turn` is kept.
2. **Ask for one tape measurement**, the longest wall that is easy to reach, and pass it as `--tape-width` (left to right on the
   plan) or `--tape-depth`. Scans are often off by a percent or two, which is a few centimetres on a sofa wall. The tape corrects all sizes.
   If tape and scan differ by more than 15%, it stops: probably two different things were measured.
3. Run `new` with the size it prints. Mark what the tape checked `exact`, and what you read off the grid `estimated`.

"North" is only the top of the plan. Use `--turn 90`, `180` or `270` if another wall should be there. For real sun, the
person must say which way a window faces: a scan does not know.

Curtains, mirrors, glass and open doors confuse scans. If a wall looks ragged or a window is missing, trust the tape.

## Photos and videos

```
lava.py look my-room --from photos/ tour.mov
```

At most 24 pictures on one sheet, `my-room/out/look.jpg`: photos, plus the sharpest frame around moments spread over each video.
Use it to note what is there, colours, materials and light. Then open a single photo only for a detail you need.

- **Never take a size from a photo by eye.** With something of known size flat against the same wall you can estimate. Mark it `estimated`.
- A photo shows what is there, not where. Positions come from the scan's grid or the tape.
- What the person owns stays, unless they say otherwise. List what you saw and ask what goes.

These show someone's home. They stay on the computer: do not commit, upload or publish them.
