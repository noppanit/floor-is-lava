from kit import box, cushion, fabric, wood


def build(size):
    w, d, h = size
    cloth, foot, arm, legs = fabric("#a39079"), wood("#3b2618", "z"), 0.2, 0.09
    seat, back = 0.42, 0.24
    cushion("base", (w - 0.012, d - 0.012, 0.2), (0, 0, legs), cloth, 0.0)
    for side in (-1, 1):
        cushion("arm", (arm, d, 0.5), (side * (w - arm) / 2, 0, legs + 0.02), cloth, 0.012)
        half = (w - 2 * arm) / 2
        cushion("seat", (half - 0.006, d - back, seat - legs - 0.17), (side * half / 2, -back / 2, legs + 0.18), cloth, 0.03)
        cushion("back", (half - 0.006, back, h - seat + 0.03), (side * half / 2, (d - back) / 2, seat - 0.03), cloth, 0.03)
        for y in (-1, 1):
            box("foot", (0.05, 0.05, legs + 0.01), (side * (w / 2 - 0.1), y * (d / 2 - 0.1), 0), foot)
