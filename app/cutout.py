"""Plain-background removal for product photos (white, grey, black or one colour behind the product).
Busy backgrounds are left alone, so a real photo is never damaged."""
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps


def cutout(im, tol=12):
    """Remove a plain background (white, grey, black or one colour) around a product photo.
    Returns (RGBA image, info), or (None, info) when the background isn't plain — keep the photo then."""
    rgb = im.convert("RGB"); w, h = rgb.size
    work = rgb.copy(); work.thumbnail((1000, 1000)); sw, sh = work.size; px = work.load()
    border = [px[x, 0] for x in range(sw)] + [px[x, sh - 1] for x in range(sw)] + \
             [px[0, y] for y in range(sh)] + [px[sw - 1, y] for y in range(sh)]
    bgc = tuple(sorted(c[i] for c in border)[len(border) // 2] for i in range(3))
    near = sum(1 for c in border if max(abs(c[i] - bgc[i]) for i in range(3)) <= tol * 2) / len(border)
    if near < 0.9:
        return None, ("busy background", round(near, 2))

    def dist(img):
        r, g, b = ImageChops.difference(img, Image.new("RGB", img.size, bgc)).split()
        return ImageChops.lighter(ImageChops.lighter(r, g), b)

    binary = dist(work).filter(ImageFilter.MedianFilter(3)).point(lambda v: 0 if v <= tol else 255)
    for (x, y) in [(x, 0) for x in range(0, sw, 4)] + [(x, sh - 1) for x in range(0, sw, 4)] + \
                  [(0, y) for y in range(0, sh, 4)] + [(sw - 1, y) for y in range(0, sh, 4)]:
        if binary.getpixel((x, y)) == 0:
            ImageDraw.floodfill(binary, (x, y), 128)
    bg = binary.point(lambda v: 255 if v == 128 else 0)
    frac = bg.histogram()[255] / (sw * sh)
    if not 0.08 <= frac <= 0.92:
        return None, ("product not found", round(frac, 2))
    fg = ImageOps.invert(bg).resize((w, h), Image.BILINEAR).point(lambda v: 255 if v > 127 else 0)
    inner = fg.filter(ImageFilter.MinFilter(5))
    outer = fg.filter(ImageFilter.MinFilter(3))          # pull the edge in a little: no halo
    ramp = dist(rgb).point(lambda v: 0 if v <= tol else 255 if v >= tol * 4 else int((v - tol) / (tol * 3) * 255))
    alpha = ImageChops.darker(outer, ImageChops.lighter(inner, ramp)).filter(ImageFilter.GaussianBlur(0.7))
    # take the background colour out of the soft edge pixels (no white or black fringe)
    from PIL import ImageMath
    chans = []
    for ch, bv in zip(rgb.split(), bgc):
        fixed = ImageMath.lambda_eval(lambda e: e["convert"]((e["v"] * 255 - bv * (255 - e["a"])) / e["max"](e["a"], 1), "L"),
                                      v=ch, a=alpha)
        chans.append(Image.composite(ch, fixed, alpha.point(lambda v: 255 if v >= 250 else 0)))
    out = Image.merge("RGBA", (*chans, alpha))
    return out.crop(out.getbbox() or (0, 0, w, h)), ("ok", round(frac, 2))
