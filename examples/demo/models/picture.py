from kit import box, paint, wood


def build(size):
    w, d, h = size
    frame, bar = wood("#2c1d13", "x"), 0.025
    box("board", (w - bar, d - 0.012, h - bar), (0, 0.006, bar / 2), paint("#efe7d8"))
    for z in (0, h - bar):
        box("rail", (w, d, bar), (0, 0, z), frame)
    for x in (-1, 1):
        box("stile", (bar, d, h - 2 * bar), (x * (w - bar) / 2, 0, bar), frame)
    for x, z, a, b, colour in ((-0.18, 0.2, 0.5, 0.42, "#a8492f"), (0.2, 0.34, 0.42, 0.38, "#2f4a4f"), (0.02, 0.14, 0.34, 0.2, "#d9a441")):
        box("shape", (a * w / 1.3, 0.006 + x * 0.002, b * h / 0.9), (x * w / 1.3, -d / 2 + 0.01, z * h / 0.9), paint(colour), 0.001)
