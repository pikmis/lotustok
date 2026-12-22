"""Render the Petals mark with a hand-drawn Santa hat. Requires Pillow."""

from math import cos, sin, tau
from pathlib import Path

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter


HERE = Path(__file__).resolve().parent
SIZE = 640
SCALE = 3
DRAW_SIZE = (SIZE * SCALE, SIZE * SCALE)


def bezier(start, *segments):
    """Sample a sequence of cubic curves in the source image's coordinate space."""
    points = [start]
    for control_a, control_b, end in segments:
        for step in range(1, 25):
            t = step / 24
            u = 1 - t
            weights = (u**3, 3 * u**2 * t, 3 * u * t**2, t**3)
            points.append(tuple(
                sum(weight * coord for weight, coord in zip(weights, coords))
                for coords in zip(start, control_a, control_b, end)
            ))
        start = end
    return points


def path_mask(points):
    mask = Image.new("L", DRAW_SIZE)
    ImageDraw.Draw(mask).polygon([(x * SCALE, y * SCALE) for x, y in points], fill=255)
    return mask


def shade(canvas, mask, color, opacity=1, blur=0, clip=None):
    if blur:
        mask = mask.filter(ImageFilter.GaussianBlur(blur * SCALE))
    if clip is not None:
        mask = ImageChops.multiply(mask, clip)
    if opacity != 1:
        mask = mask.point([round(value * opacity) for value in range(256)])
    layer = Image.new("RGBA", DRAW_SIZE, color)
    layer.putalpha(mask)
    canvas.alpha_composite(layer)


def gradient(canvas, mask, top, bottom, *stops):
    colors = [(offset, ImageColor.getrgb(color)) for offset, color in stops]
    rows = []
    for row in range(DRAW_SIZE[1]):
        position = (row / SCALE - top) / (bottom - top)
        if position <= 0 or position >= 1:
            rows.append(colors[0 if position <= 0 else -1][1])
            continue
        for (start, first), (end, last) in zip(colors, colors[1:]):
            if position <= end:
                ratio = (position - start) / (end - start)
                rows.append(tuple(round(a + (b - a) * ratio) for a, b in zip(first, last)))
                break
    strip = Image.new("RGB", (1, DRAW_SIZE[1]))
    strip.putdata(rows)
    layer = strip.resize(DRAW_SIZE).convert("RGBA")
    layer.putalpha(mask)
    canvas.alpha_composite(layer)


def render_hat():
    crown = path_mask(bezier(
        (146, 184),
        ((151, 164), (153, 144), (153, 123)),
        ((139, 131), (133, 149), (120, 156)),
        ((112, 160), (107, 151), (111, 139)),
        ((119, 108), (141, 80), (166, 71)),
        ((192, 61), (213, 73), (233, 94)),
        ((253, 115), (280, 129), (292, 148)),
        ((297, 155), (300, 164), (301, 173)),
        ((247, 171), (184, 176), (146, 184)),
    ))
    cuff = path_mask(bezier(
        (152, 174),
        ((159, 170), (168, 169), (174, 166)),
        ((202, 156), (239, 151), (267, 152)),
        ((279, 152), (286, 151), (294, 154)),
        ((301, 156), (306, 163), (306, 171)),
        ((308, 180), (303, 187), (297, 189)),
        ((291, 192), (283, 189), (275, 190)),
        ((243, 189), (204, 196), (177, 206)),
        ((169, 209), (161, 213), (153, 210)),
        ((147, 209), (144, 203), (142, 197)),
        ((139, 187), (142, 180), (152, 174)),
    ))
    pom_points = []
    for step in range(120):
        angle = tau * step / 120
        radius = 21 + 1.2 * sin(7 * angle) + 0.8 * cos(11 * angle)
        pom_points.append((115 + radius * cos(angle), 155 + radius * sin(angle)))
    pom = path_mask(pom_points)

    hat = Image.new("RGBA", DRAW_SIZE)
    silhouette = ImageChops.lighter(ImageChops.lighter(crown, cuff), pom)
    shadow = Image.new("L", DRAW_SIZE)
    shadow.paste(silhouette, (2 * SCALE, 5 * SCALE))
    shade(hat, shadow, "#4a182d", opacity=0.16, blur=6)

    gradient(hat, crown, 69, 177,
             (0, "#fb6476"), (0.32, "#e82d4c"), (0.68, "#c1143a"), (1, "#860b2e"))
    fold = path_mask(bezier(
        (116, 153),
        ((126, 128), (150, 100), (170, 104)),
        ((159, 120), (170, 140), (155, 164)),
        ((145, 171), (126, 162), (116, 153)),
    ))
    shade(hat, fold, "#72092c", opacity=0.40, blur=5, clip=crown)
    highlight = path_mask(bezier(
        (133, 109),
        ((150, 80), (176, 70), (194, 75)),
        ((210, 78), (223, 91), (232, 102)),
        ((207, 89), (197, 88), (180, 90)),
        ((159, 89), (146, 103), (133, 109)),
    ))
    shade(hat, highlight, "#ffb0ac", opacity=0.48, blur=6, clip=crown)

    gradient(hat, cuff, 153, 211,
             (0, "#fff6f1"), (0.29, "#fffdfa"), (0.63, "#faefed"), (1, "#d5b9c0"))
    cuff_edge = ImageChops.subtract(cuff, cuff.filter(ImageFilter.MinFilter(9)))
    shade(hat, cuff_edge, "#8f6070", opacity=0.28)

    gradient(hat, pom, 133, 177,
             (0, "#fffafa"), (0.43, "#fff8f1"), (0.77, "#eee0e5"), (1, "#ccb0bf"))
    pom_edge = ImageChops.subtract(pom, pom.filter(ImageFilter.MinFilter(7)))
    shade(hat, pom_edge, "#8f6070", opacity=0.25)
    return hat.resize((SIZE, SIZE), Image.Resampling.LANCZOS)


def main():
    with Image.open(HERE / "petals.jpg") as source:
        icon = Image.alpha_composite(source.convert("RGBA"), render_hat())
    icon.convert("RGB").save(HERE / "petals-new-year.png", optimize=True)


if __name__ == "__main__":
    main()
