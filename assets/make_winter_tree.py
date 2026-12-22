"""Draw LotusTok's winter landscape. Run with Python, skia-python, numpy and Pillow.
The APK ships the result, so a normal app build needs no graphics dependencies.
Coordinates match WinterTree.java: x = 0 at centre, y = 0 at the top.
"""
from math import cos, sin, pi, atan2, hypot
from pathlib import Path
from random import Random

import numpy as np
from PIL import Image
import skia

rng = Random(1224)
rand = rng.uniform
W, H, SCALE = 864, 960, 3
surface = skia.Surface(W * SCALE, H * SCALE)
c = surface.getCanvas()
c.scale(SCALE, SCALE)
c.translate(W / 2, 0)


def paint(fill, stroke=0):
    p = skia.Paint(AntiAlias=True)
    if isinstance(fill, int):
        p.setColor(fill)
    else:
        p.setShader(fill)
    if stroke:
        p.setStyle(skia.Paint.kStroke_Style)
        p.setStrokeCap(skia.Paint.kRound_Cap)
        p.setStrokeJoin(skia.Paint.kRound_Join)
        p.setStrokeWidth(stroke)
    return p


def gradient(x, y, u, v, *colors):
    return skia.GradientShader.MakeLinear([(x, y), (u, v)], colors)


def vertical(y, v, *colors):
    return gradient(0, y, 0, v, *colors)


def path(points, fill, stroke=0):
    p = skia.Path().moveTo(*points[0])
    for pt in points[1:]:
        if len(pt) == 2:
            p.lineTo(*pt)
        elif len(pt) == 4:
            p.quadTo(*pt)
        else:
            p.cubicTo(*pt)
    if not stroke:
        p.close()
    c.drawPath(p, paint(fill, stroke))


def box(x, y, w, h, color, radius=0):
    c.drawRoundRect(skia.Rect.MakeXYWH(x, y, w, h), radius, radius, paint(color))


def dot(x, y, r, color):
    c.drawCircle(x, y, r, paint(color))


def glow(x, y, r, color, aspect=1):
    c.save()
    c.translate(x, y)
    c.scale(1, aspect)
    fade = skia.GradientShader.MakeRadial((0, 0), r,
        [color, (color & 0xffffff) | (int((color >> 24) * .35) << 24), color & 0xffffff], [0, .36, 1])
    dot(0, 0, r, fade)
    c.restore()


def sparkle(x, y, r, color):
    path([(x, y-r), (x, y, x+r*.67, y), (x, y, x, y+r),
          (x, y, x-r*.67, y), (x, y, x, y-r)], color)


def sky():
    box(-432, 0, W, 720, vertical(0, 637, 0xff080e2e, 0xff141d55, 0xff29377d,
                                  0xff6354a2, 0xffdc87ac, 0xffffcb95))
    # Aurora curtains with a sharply folded lower edge.
    for j in range(2):
        for i in range(-864, 865):
            x = i / 2
            y = (185 + 90*sin(x*.009+1.8) + 38*sin(x*.016+1)
                 if j == 0 else 319 + 60*sin(x*.012+2.7) + 21*sin(x*.024+2.6))
            intensity = rand(.8, 1) * (.59 + .24*sin(x*.031) + .17*sin(x*.057))
            hue = 0x48ffdb if j == 0 else 0x75afff
            box(x-.1, y-195, .7, 221, skia.GradientShader.MakeLinear([(x, y-195), (x, y+26)],
                [0x004697e7, int(50*intensity)<<24 | 0x58eaff, int(138*intensity)<<24 | hue,
                 hue], [0, .65, .88, 1]))
    for i in range(1160):
        x, y, r = rand(-432, 432), rand(0, 490), rand(.18, 1)
        dot(x, y, r, rng.choice([0xaaddfaff, 0x90fffada, 0x80ddeaff]))
        if i % 39 == 0:
            glow(x, y, 11, 0x70c2dfff)
            sparkle(x, y, r*6, 0xfff4fcff)
    x, y = 136, 194
    glow(x, y, 99, 0x60f4ddff)
    glow(x, y, 40, 0x80ffdfbb)
    path([(x+10, y-20), (x-22, y-11, x-9, y+24, x+21, y+9),
          (x+4, y+41, x-32, y+15, x-20, y-8), (x-12, y-25, x+10, y-20)],
         vertical(y-20, y+20, 0xffffffff, 0xffffde92))
    for x, y, length in [(-125, 239, 94), (-162, 269, 40), (267, 311, 95)]:
        path([(x-1, y+1), (x+length*.5, y-length*.37, x+length, y-length*.6),
              (x+length*.5, y-length*.38, x-1, y-1)], gradient(x, y, x+length, y-length*.6,
             0xfff0faff, 0x00ccefff))
        dot(x, y, 1.6, 0xffedffff)
        sparkle(x, y, 5, 0xffffffff)
        glow(x, y, 10, 0x95b2f8ff)
    # Long streaks of pink cloud across the valley.
    for i in range(62):
        x, y, w = rand(-440, 440), rand(331, 519), rand(31, 139)
        glow(x, y, w, 0x34ffb0bf, rand(.02, .09))


def pine(x, y, h, base, snow):
    w = h * rand(.12, .2)
    box(x-w*.06, y-h*.85, w*.12, h*.85, base)
    for i in range(9, 0, -1):
        v = y-h+h*(i-1)*.09
        for sign in [-1, 1]:
            a = sign * w * (i/9)**.72 * rand(.8, 1.13)
            b = h*rand(.147, .21)
            path([(x-sign, v), (x+a*.38, v+b*.66, x+a, v+b), (x+a*.72, v+b*1.03),
                  (x+a*.83, v+b*1.18), (x+a*.45, v+b*1.09), (x+a*.58, v+b*1.26),
                  (x-sign, v+b*1.14)], base)
            path([(x, v), (x+a*.46, v+b*.61, x+a, v+b*.93),
                  (x+a*.68, v+b*.96, x+a*.45, v+b*.81), (x+a*.5, v+b*.93),
                  (x+a*.28, v+b*.83, x, v+b*.52)], snow)


def cabin(x, y, size):
    c.save()
    c.translate(x, y)
    c.scale(size, size)
    for i in range(21):
        glow(22+sin(i*.27)*3+i*.65, -60-i*2.8, 6+i*.55, 0x26ffeaff)
    box(-24, -34, 63, 34, 0xff35284e)
    box(20, -58, 6, 26, 0xff453966)
    box(19, -61, 9, 5, 0xffeee8ff, 2)
    path([(-24, 0), (-24, -32), (-5, -54), (14, -32), (14, 0)], 0xff724059)
    for i in range(8):
        box(-24, -32+i*4, 63, 1.3, 0x77291037)
    path([(-5, -56), (23, -56), (45, -30), (14, -30)], vertical(-56, -30, 0xffffdcee, 0xff909edb))
    path([(-29, -27), (-5, -54), (16, -27), (43, -27)], 0xff402c50, 5)
    path([(-29, -30), (-5, -57), (16, -30), (43, -30)], 0xfff9eaff, 6)
    for i in range(14):
        x = i*5-26
        v = -25-min(23, max(0, (21-abs(x+5))*1.2))
        glow(x, v, 5, 0x88ff944a)
        dot(x, v, .88, 0xffffdb8d)
    for u, v in [(-14, -14), (3, -14), (-5, -34), (26, -14)]:
        glow(u, v, 22, 0xecff753a)
        box(u-4, v-6, 8, 12, 0xff91312a, 1)
        box(u-3, v-5, 6, 10, vertical(v-5, v+5, 0xfffffcb9, 0xffff941a), .8)
        box(u-.4, v-5, .8, 10, 0xffcc6741)
        box(u-3, v-1, 6, .7, 0xffcc6741)
        box(u-5, v+5, 10, 2, 0xffffe5ee, 1)
    glow(-5, 0, 59, 0x90ffaf84, .22)
    c.restore()


def valley():
    for j in range(3):
        ridge = []
        for x in range(-440, 441, 3):
            y = 439+48*j+sin(x*.021+j*2)*35+sin(x*.063+.3)*7+sin(x*.145)*3+rand(-3, 3)
            ridge.append((x, y))
        path(ridge+[(441, 650), (-441, 650)],
             vertical(393+j*48, 560+j*48, [0xffae7caf, 0xff7761a2, 0xff514d94][j], 0xffefa2b3))
        for x, y in ridge:
            if j == 0:
                path([(x, y), (x-14, y+17), (x+6, y+4)], 0x39ffcfdd)
            else:
                pine(x, y+10, rand(10, 32), 0xff8f6b9c, 0x559b83b2)
    for i in range(170):
        x, y = rand(-432, 432), rand(529, 573)
        glow(x, y, 11, 0x80ffb050)
        dot(x, y, rand(.6, 1.7), 0xffffdfa1)
    path([(-432, 568), (-122, 514, 20, 642, 432, 534), (432, 960), (-432, 960)], 0xffc4b1e0)
    for x in range(-440, 450, 7):
        pine(x, 615+17*sin(x*.03), rand(46, 109), 0xff4e4786, 0xff928ac6)
    # Follow one snow line for the houses, their warm reflections and the banks.
    def snowline(x):
        return 603+19*sin(x*.022)

    houses = [(-355, .91), (-261, .78), (-200, .61), (-155, .96),
              (104, .65), (157, .94), (216, .66), (280, .96), (348, .84)]
    for x, size in houses:
        cabin(x, snowline(x), size)
    path([(x, snowline(x)-4) for x in range(-440, 441, 3)] + [(440, 741), (-440, 741)],
         vertical(583, 672, 0xfff9d6eb, 0xff9ea2dc, 0xff646fbb))
    for x, size in houses:
        glow(x, snowline(x)-3, size*46, 0xeaffc787, .35)
        glow(x, snowline(x)-1, size*32, 0x88fffad1, .13)
    for x in range(-430, 443, 21):
        pine(x, 701+rand(-24, 24), rand(110, 195) if abs(x) > 210 else rand(46, 80),
             0xff253569, 0xff859cdb)
    path([(-440, 633), (-275, 627, 122, 759, 440, 628), (440, 960), (-440, 960)],
         vertical(655, 960, 0xffe3dfff, 0xffa6b9f5, 0xff697dc1))
    path([(-440, 748), (-282, 694, 172, 820, 440, 648), (440, 960), (-440, 960)],
         vertical(707, 920, 0xffe3eaff, 0xff96afea, 0xff5365ab))
    for x in [-407, -341, -273, -238, 240, 295, 350, 398]:
        pine(x, rand(717, 793), rand(225, 354), 0xff172853, 0xff627cb7)
    path([(-440, 769), (-213, 704, 146, 892, 440, 713), (440, 960), (-440, 960)],
         vertical(750, 960, 0xffdee6ff, 0xffa0b6f0, 0xff5967ac))
    glow(0, 784, 249, 0xff393872, .31)
    glow(-12, 787, 172, 0xff151e4c, .23)
    for x in [-102, 105]:
        glow(x, 800, 135, 0xcaffdab6, .48)
    for i in range(140):
        glow(rand(-420, 420), rand(795, 959), rand(4, 62), 0x45dadfff, rand(.025, .07))
    for i in range(1000):
        x, y = rand(-430, 430), rand(727, 960)
        dot(x, y, rand(.35, 1.25), 0x80fcffff)
        if i % 22 == 0:
            sparkle(x, y, 4, 0xffeefaff)
    for x in [-310, -260, -216, 214, 259, 314]:
        pine(x, rand(1000, 1040), rand(163, 232), 0xff253965, 0xff9bbcf2)


def spray(x, y, u, v, width, light, frost):
    # Lance-shaped clusters with fine needles along both edges.
    dx, dy = u-x, v-y
    length = hypot(dx, dy)
    a, b = -dy/length*width, dx/length*width
    mid = [0xff11404c, 0xff0f5456, 0xff126459, 0xff19765f][light]
    tip = [0xff17716d, 0xff24957c, 0xff45ab89, 0xff78c9a5][light]
    g = gradient(x, y, u, v, 0xff062739, mid, tip)
    path([(x, y), (x+dx*.55+a, y+dy*.55+b, u, v),
          (x+dx*.55-a, y+dy*.55-b, x, y)], g)
    for side in (-1, 1):
        for i in range(10):
            t = i*.067
            spread = side * rand(.38, .8) * (1-t*.7)
            reach = t+rand(.19, .36)
            ex, ey = x+dx*reach+a*spread, y+dy*reach+b*spread
            color = tip if i > 4 and rng.random() < .28 else g
            path([(x+dx*t, y+dy*t), (ex, ey), (x+dx*(t+.24), y+dy*(t+.24))], color)
    if frost:
        path([(x+dx*.38, y+dy*.38), (x+dx*.56+a*.47, y+dy*.56+b*.47, u, v),
              (x+dx*.8-a*.49, y+dy*.8-b*.49, x+dx*.38, y+dy*.38)],
             gradient(x, y, u, v, 0x0054bfc7, 0xccafe6f1, 0xfffffaff))


def fir():
    rng.seed(24)
    box(-13, 667, 26, 122, gradient(-13, 0, 13, 0, 0xff372139, 0xff995335, 0xff391c30))
    path([(0, 199), (161, 741), (0, 793, -161, 741)], 0xff061c33)
    for layer in range(12, -1, -1):
        t = layer/12
        radius = 23 + 167*t
        y = 210 + t*433
        depth = 52 + t*44
        count = int(9+19*t)
        branches = [2*pi*(i+rand(-.31,.31))/count for i in range(count)]
        for angle in sorted(branches, key=sin):
            front = sin(angle)
            reach = cos(angle)*radius*rand(.88, 1.04)
            drop = depth+front*radius*.22+rand(-10, 10)
            amp = 11+t*11
            # A curved spine supports two rows of drooping, outward-pointing sprays.
            def spine(s):
                return reach*s, y+drop*s + amp*sin(pi*s)

            for i in range(4, 11):
                s = i*.092
                x, v = spine(s)
                direction = atan2(drop+amp*pi*cos(pi*s), reach)
                light = min(3, max(0, int(rand(-1, 1.8)+s*1.65+front*.52)))
                for side in [-1, 1] if i < 10 else [0]:
                    theta = direction + side*rand(.36, .98)
                    size = (21+20*t)*rand(.72, 1.16)*(1.6-s)
                    u = x+size*cos(theta)
                    w = v+size*sin(theta)+size*.21
                    frost = i >= 8 and rng.random() < (.27 if light >= 2 else .05)
                    spray(x, v, u, w, 8+8*t, light, frost)


    for i in range(6, -1, -1):
        for k in [-1, 0, 1]:
            spray(0, 199+5*i, k*(7+i*2.5), 223+i*6+rand(-5, 5), 10, rng.randrange(1, 4), i%3 == 0)


def star(x, y, r):
    glow(x, y, 102, 0x9aff8828)
    glow(x, y, 56, 0xcaffab28)
    points = []
    for i in range(10):
        a = pi*i/5
        length = r if i%2 == 0 else r*.46
        points.append((x+sin(a)*length, y-cos(a)*length))
    path(points+[points[0]], 0xffffec8f, 2.4)
    for i, pt in enumerate(points):
        color = [0xfffff8b6, 0xffffc442, 0xffffea83, 0xfff69724, 0xffffd44c][i//2]
        path([(x, y), pt, points[(i+1)%10]], gradient(x, y, *pt, 0xfffff9be,
             color if i%2 == 0 else 0xffe88724))
    glow(x, y, 20, 0xaaffffcb)
    sparkle(x, y, 9, 0xffffffff)
    for pt in points[::2]:
        sparkle(*pt, 4, 0xffffffd8)


def bauble(x, y, r, palette):
    glow(x, y+4, r*1.85, 0xe0001023)
    box(x-r*.22, y-r*1.25, r*.44, r*.39, gradient(x-3, y, x+3, y, 0xffa54c14, 0xffffdc7f, 0xff9d4512), 1)
    fill = skia.GradientShader.MakeRadial((x-r*.36, y-r*.46), 1.6*r,
                                         palette, [0, .4, .77, .94, 1])
    dot(x, y, r, fill)
    path([(x-r*.8, y-r*.3), (x-r*.61, y-r*.92, x+r*.05, y-r*.85)], 0x98fff9df, r*.072)
    dot(x-r*.42, y-r*.45, r*.17, 0xccfff7e1)
    dot(x-r*.14, y-r*.57, r*.07, 0xfffffaf3)
    dot(x+r*.61, y+r*.17, r*.06, 0xffffe89c)


def shaped_ornament(style, colors):
    # All silhouettes fit the same hanger and are drawn in a local 128px tile.
    if style == 0:
        bauble(0, 0, 32, colors)
        return
    pearl, lit, dark, rim, edge = colors
    glow(0, 6, 55, 0xcd001328)
    path([(0, -29), (0, -42)], 0xffedab43, 5)
    box(-7, -38, 14, 8, gradient(-7, 0, 7, 0, 0xffb96912, 0xffffe6a2, 0xffdb841e), 2)
    if style in (1, 2):
        # Alternating faces catch the light from above and to the left.
        if style == 1:
            pts = [(sin(k*pi/5)*r, -cos(k*pi/5)*r) for k in range(10)
                   for r in [37 if k % 2 == 0 else 18]]
        else:
            pts = [(0, -37), (27, -8), (23, 10), (0, 38), (-23, 10), (-27, -8)]
        path(pts+[pts[0]], edge, 3)
        for k, pt in enumerate(pts):
            nxt = pts[(k+1) % len(pts)]
            path([(-5, -7), pt, nxt], gradient(-5, -7, *pt,
                 pearl if k%2 == 0 else lit, [lit, dark, rim, lit, dark, pearl][k%6]))
        if style == 2:
            path([(0, -37), (11, -8), (0, 38), (-11, -8)], vertical(-37, 38, pearl, lit, dark, rim))
            path([(-27, -8), (-11, -8), (0, -37)], 0xc9edffff)
            path([(-11, -8), (11, -8), (0, 38)], 0x6999ffff)
        sparkle(-7, -9, 12, 0xffffffff)
    elif style == 3:
        for i in range(6):
            c.rotate(60)
            for points in [[(0, 0), (0, -33)], [(-10, -27), (0, -17), (10, -27)]]:
                path(points, 0xff5f96e7, 10)
                path(points, 0xffeeffff, 7)
            dot(0, -34, 5, 0xffdcfaff)
        dot(0, 0, 10, 0xff98cfff)
        sparkle(0, 0, 13, 0xffffffff)
    else:
        if style == 4:
            outline = [(0, 32), (-8, 24, -36, 6, -36, -12), (-36, -34, -12, -39, 0, -21),
                       (12, -39, 36, -34, 36, -12), (36, 6, 8, 24, 0, 32)]
            glint = [(-27, -10), (-26, -23, -16, -25)]
        else:
            outline = [(0, -36), (8, -24, 29, -9, 29, 8), (29, 44, -29, 44, -29, 8),
                       (-29, -9, -8, -24, 0, -36)]
            glint = [(-20, 5), (-19, -3, -10, -12)]
        path(outline, edge, 2.7)
        path(outline, skia.GradientShader.MakeRadial((-16, -18), 56, colors, [0, .38, .78, .96, 1]))
        path(glint, 0xe2ffffff, 4)
        sparkle(14, 5, 8, 0xccffffff)


def ornament_sheet():
    # Transparent 128px tiles, centered on a ball of radius 32, including cap and shadow.
    colors = [
        [0xffffa686, 0xffff2841, 0xff8d0027, 0xffff5847, 0xffffae4f],
        [0xfffffdc0, 0xffffbe33, 0xffa2460d, 0xffffcc69, 0xffffef81],
        [0xffbafcff, 0xff25c6e8, 0xff175195, 0xff50ebff, 0xffbbffff],
        [0xfffffaff, 0xffeee3ff, 0xff8072ac, 0xffc2d7ff, 0xffffffff],
        [0xffffceea, 0xffff5381, 0xff991755, 0xffff5a90, 0xffffa89b],
        [0xfff0caff, 0xffa164ff, 0xff491b86, 0xffc473f4, 0xfff0caff],
    ]
    c.resetMatrix()
    c.clear(0)
    for i, palette in enumerate(colors):
        c.save()
        c.translate(64+i*128, 64)
        shaped_ornament(i, palette)
        c.restore()
    surface.makeImageSnapshot(skia.IRect.MakeWH(128*len(colors), 128)).save(
        str(Path(__file__).with_name('winter_ornaments.png')), skia.kPNG)


def decorate():
    for row, (y, radius) in enumerate([(263, 24), (319, 46), (389, 65), (461, 90),
                                       (543, 116), (621, 133), (700, 159)]):
        sign = (-1)**row

        def cord(t):
            return t*radius, y+(1-t*t)*(.22*radius+10)+t*sign*(radius*.13+3)

        path([cord(i/60) for i in range(-60, 61)], 0xffc3833e, 1.25)
        count = round(radius/9)
        for i in range(count+1):
            x, v = cord(i/count*2-1)
            glow(x, v, 23, 0x80ff740d)
            glow(x, v, 10, 0xeeff9d1d)
            dot(x, v, 2.85, 0xffffd858)
            dot(x, v, 2.1, 0xffffffcf)
            if i%4 == row%4:
                sparkle(x, v, 7, 0xfffffdc8)
    star(0, 189, 34)


def bow(tape):
    # Fold the satin over itself, with a dark underside and a narrow reflective rim.
    dark, mid, light, shine = tape
    for side in (-1, 1):
        c.save()
        c.scale(side, 1)
        c.rotate(8 if side > 0 else -4)
        path([(0, 1), (16, -29, 41, -32, 39, -14), (37, -2, 13, 3, 0, 1)],
             gradient(6, 2, 38, -15, mid, dark, mid, dark))
        path([(0, 1), (18, -12, 36, -11, 33, -21), (46, -11, 20, 1, 0, 1)],
             gradient(2, 0, 35, -12, dark, mid, light, mid))
        path([(-1, 0), (16, -41, 45, -25, 38, -11),
              (36, -29, 19, -15, 3, 3)], gradient(1, 1, 38, -21, dark, mid, shine, light, mid, light))
        path([(1, -3), (14, -29, 33, -31, 38, -18)], light, 1)
        path([(0, 2), (19, 0, 32, 3, 34, 18), (28, 14), (21, 19),
              (26, 10, 19, 6, 0, 4)], gradient(6, 0, 30, 16, dark, light, shine, mid, dark))
        c.restore()
    box(-7, -7, 14, 14, gradient(-8, -1, 8, 1, dark, mid, shine, light, mid, dark), 4)


def gift(x, y, w, h, angle, paper, tape, pattern):
    # Orthographic projection: the two visible sides are skewed rectangles.
    c.save()
    c.translate(x, y)
    c.scale(w/100, w/100)
    h = h*100/w
    glow(0, 1, 103, 0x996456ad, .26)
    glow(0, 1, 72, 0xff252551, .23)
    if angle < 0:
        c.scale(-1, 1)
    a, b = 100*cos(abs(angle)), 100*sin(abs(angle))
    left, right = -(a+b)/2, (a+b)/2
    front = left+a
    top = b*.23
    dark, mid, light, shine = paper
    shade, satin, silk, gleam = tape
    for side, start, end, rise in [(False, left, front, -top), (True, right, front, -a*.23)]:
        c.save()
        c.translate(start, rise+top*.65)
        c.skew(0, rise/(start-end))
        c.scale((end-start)/100, 1)
        fill = gradient(0, -h, 68, 0, mid, dark) if side else gradient(0, -h, 94, 0, light, mid, dark)
        box(0, -h, 100, h, fill, 1)
        if pattern:
            for j in range(18, int(h)-2, 16):
                for i in range(9+j%32//2, 98, 24):
                    if pattern == 'stars':
                        sparkle(i, -h+j, 5, 0xaaffe49d)
                        dot(i-7, -h+j+5, 1.25, 0xccffe8b2)
                    else:
                        for k in range(3):
                            dx, dy = 4.7*cos(k*pi/3), 4.7*sin(k*pi/3)
                            path([(i-dx, -h+j-dy), (i+dx, -h+j+dy)], 0xbfffffff, 1.45)
        lid = min(18, h*.25)
        box(-2, -h, 104, lid+8, vertical(-h+lid, -h+lid+8, 0x9c280e32, 0x002a102e))
        box(-3, -h, 106, lid, vertical(-h, -h+lid, light, mid, dark) if side else
            vertical(-h, -h+lid, shine, light, mid), 1)
        box(40, -h, 20, h, gradient(40, 0, 60, 0, shade, satin, silk, satin, shade) if side else
            gradient(40, 0, 60, 0, satin, silk, gleam, silk, satin))
        box(40, -h, 20, lid+6, vertical(-h, -h+lid+6, 0x88ffffff, 0x11ffffff, 0x84220919, 0x00220919))
        c.restore()
    c.translate(0, -h-(a+b)*.115+top*.65)
    # Top face with crossed ribbons.
    c.save()
    c.scale(1, .23)
    c.rotate(abs(angle)*180/pi)
    box(-53, -53, 106, 106, gradient(-53, 0, 53, 0, shine, light), 2)
    for i in range(2):
        c.rotate(90)
        box(-53, -10, 106, 20, gradient(0, -10, 0, 10, satin, gleam, silk))
    c.restore()
    glow(0, 0, 43, 0x993c0f32, .37)
    bow(tape)
    c.restore()


def presents():
    berry = [0xff810832, 0xffd3193b, 0xffff5344, 0xffffba73]
    sun = [0xffa43a0b, 0xfff88c0e, 0xffffd651, 0xffffffc4]
    ice = [0xff104a74, 0xff108f9d, 0xff39dac2, 0xffc6ffef]
    pearl = [0xffa45c68, 0xfff5b695, 0xffffefce, 0xffffffff]
    gift(-108, 800, 70, 61, .36, berry, sun, 'stars')
    gift(-55, 823, 46, 43, -.52, pearl, berry, None)
    gift(-151, 819, 37, 32, -.51, ice, sun, 'snow')
    gift(103, 796, 54, 78, -.47, ice, sun, 'snow')
    gift(145, 807, 41, 43, .36, sun, berry, None)
    gift(69, 825, 68, 45, -.31, berry, sun, 'stars')


if __name__ == '__main__':
    sky()
    valley()
    fir()
    decorate()
    presents()
    # Subtle dither keeps the gradients smooth on phone displays.
    rgb = surface.makeImageSnapshot().toarray(colorType=skia.ColorType.kRGBA_8888_ColorType)
    scene = Image.fromarray(rgb[:, :, :3]).resize((2*W, 2*H), Image.Resampling.LANCZOS)
    noise = np.random.default_rng(42).normal(0, 1.6, (H*2, W*2, 1))
    scene = Image.fromarray(np.clip(np.asarray(scene)+noise, 0, 255).astype('uint8'))
    scene.save(Path(__file__).with_name('winter_tree.webp'), quality=94, method=6)
    ornament_sheet()
