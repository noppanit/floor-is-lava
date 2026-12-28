from kit import box, metal, wood


def build(size):
    w, d, h = size
    grain, across, brass = wood("#6b4226", "z"), wood("#6b4226", "x"), metal()
    leg, door, gap, front = 0.14, 0.02, 0.004, 0.02
    box("body", (w, d - front - door, h - leg), (0, (front + door) / 2, leg), across)
    for i in range(4):
        wide = w / 4
        x = -w / 2 + wide * (i + 0.5)
        box("door", (wide - gap, door, h - leg - 2 * gap), (x, -d / 2 + front + door / 2, leg + gap), grain, 0.002)
        box("pull", (0.012, front, 0.16), (x + (wide / 2 - 0.035) * (1 if i % 2 == 0 else -1), -d / 2 + front / 2, leg + (h - leg) * 0.5), brass, 0.002)
    for x in (-1, 1):
        for y in (-1, 1):
            box("leg", (0.03, 0.03, leg + 0.005), (x * (w / 2 - 0.08), y * (d / 2 - 0.08), 0), brass, 0.002)
