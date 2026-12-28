from kit import cylinder, lathe, stone


def build(size):
    w, _, h = size
    top, mat = 0.04, stone("#cfc6b6")
    cylinder("top", w / 2, top, (0, 0, h - top), mat, 0.008)
    lathe("foot", [(w * 0.3, 0), (w * 0.3, 0.02), (w * 0.2, h * 0.4), (w * 0.26, h - top)], (0, 0, 0), mat)
