from kit import cylinder, glow, lathe, metal


def build(size):
    w, _, h = size
    brass, shade = metal(), 0.28
    cylinder("foot", 0.14, 0.02, (0, 0, 0), brass)
    cylinder("pole", 0.009, h - 0.06, (0, 0, 0.015), brass, 0.001)
    r, wall = w / 2, 0.002
    lathe("shade", [(r - wall, 0), (r, 0), (r * 0.8, shade), (r * 0.8 - wall, shade), (r - wall, 0.001)], (0, 0, h - shade), glow("#ffdfb0", 1.6))
