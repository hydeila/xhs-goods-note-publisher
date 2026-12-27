#!/usr/bin/env python3
"""Cut a product out of a white-background studio shot (RGBA PNG, cropped to content).

Heuristics that worked on real Xiaohongshu goods images (Pillow + numpy):
  * background = flood fill from the image edges over near-white pixels
    (min(R,G,B) >= thresh), so white parts INSIDE the product stay intact
  * grey contact shadow at the bottom is dropped by colour rules inside a band
  * erode the alpha by 1px to kill the white fringe, then feather 0.7px
Requires: pillow, numpy.

Usage:
  python cutout.py in.png out.png [--box l,t,r,b] [--thresh 242] [--no-shadow] [--no-erode]
"""
import argparse
import sys

try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
except Exception as exc:  # pragma: no cover
    print("ERROR: pillow + numpy required (python -m pip install pillow numpy): %s" % exc, file=sys.stderr)
    raise SystemExit(2)


def cutout(path, box=None, thresh=242, shadow_band=0.84, shadow_min=150, shadow_chroma=35,
           erode=True, feather=0.7, seeds_step=6):
    """Return RGBA Image cropped to the product. box=(l,t,r,b) pre-crops the source."""
    im = Image.open(path).convert("RGB")
    if box:
        im = im.crop(tuple(box))
    a = np.asarray(im).astype(np.int16)
    mn = a.min(axis=2)
    mx = a.max(axis=2)

    whitish = mn >= thresh
    # mask MUST be a copy: Pillow floodfill does not write into an array-backed image in place
    mask = Image.fromarray((whitish * 255).astype(np.uint8), mode="L").copy()
    w, h = mask.size
    for x in range(0, w, seeds_step):
        for xy in ((x, 0), (x, h - 1)):
            if mask.getpixel(xy) == 255:
                ImageDraw.floodfill(mask, xy, 128, thresh=0)
    for y in range(0, h, seeds_step):
        for xy in ((0, y), (w - 1, y)):
            if mask.getpixel(xy) == 255:
                ImageDraw.floodfill(mask, xy, 128, thresh=0)

    bg = np.asarray(mask) == 128
    alpha = np.where(bg, 0, 255).astype(np.uint8)

    if shadow_band is not None:
        band = np.zeros_like(alpha, dtype=bool)
        band[int(h * shadow_band):, :] = True
        shadowish = (mn >= shadow_min) & ((mx - mn) <= shadow_chroma)
        alpha[band & shadowish] = 0

    am = Image.fromarray(alpha, mode="L")
    if erode:
        am = am.filter(ImageFilter.MinFilter(3))
    if feather:
        am = am.filter(ImageFilter.GaussianBlur(feather))

    rgba = im.convert("RGBA")
    rgba.putalpha(am)
    bbox = am.getbbox()
    return rgba.crop(bbox) if bbox else rgba


def main():
    ap = argparse.ArgumentParser(description="White-background product cutout -> RGBA PNG.")
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--box", default=None, help="pre-crop 'l,t,r,b' in source pixels")
    ap.add_argument("--thresh", type=int, default=242, help="min(R,G,B) counted as white (default 242)")
    ap.add_argument("--shadow-band", type=float, default=0.84,
                    help="fraction of height where grey contact shadow is dropped (default 0.84; 0 disables)")
    ap.add_argument("--no-erode", action="store_true", help="skip 1px alpha erosion")
    args = ap.parse_args()
    box = tuple(int(v) for v in args.box.split(",")) if args.box else None
    out = cutout(args.src, box=box, thresh=args.thresh,
                 shadow_band=None if args.shadow_band <= 0 else args.shadow_band,
                 erode=not args.no_erode)
    out.save(args.dst)
    print("cutout %s -> %s  %dx%d" % (args.src, args.dst, out.width, out.height))


if __name__ == "__main__":
    main()
