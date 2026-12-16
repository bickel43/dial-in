"""Draws packaging/dial-in.ico from the same shapes as app/web/icon.svg (needs Pillow)."""
import os
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))


def draw(size):
    s = size / 32.0
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, size - 1, size - 1], radius=7 * s, fill="#1f6f5c")
    w = max(1, round(2.4 * s))
    for x1, x2, y in ((8, 24, 22), (10, 22, 18), (12, 20, 14)):
        d.line([(x1 * s, y * s), (x2 * s, y * s)], fill="#ffffff", width=w)
        for x in (x1, x2):  # round caps
            d.ellipse([x * s - w / 2, y * s - w / 2, x * s + w / 2, y * s + w / 2], fill="#ffffff")
    d.line([(16 * s, 5 * s), (16 * s, 10 * s)], fill="#9fe1cb", width=w)
    d.ellipse([14 * s, 9 * s, 18 * s, 13 * s], fill="#9fe1cb")
    return img


if __name__ == "__main__":
    big = draw(256)
    big.save(os.path.join(HERE, "dial-in.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    big.save(os.path.join(HERE, "dial-in.png"))
    print("wrote dial-in.ico")
