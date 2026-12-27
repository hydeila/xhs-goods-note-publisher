#!/usr/bin/env python3
"""Recipe-driven 3:4 composite builder for Xiaohongshu note images (default 1080x1440).

Product pixels ALWAYS come from original goods photos (cutout/crop); backgrounds can be
AI-generated empty scenes, solid colours, or gradients.  A recipe is a JSON file:

{
  "size": [1080, 1440],
  "output_dir": "out_imgs",
  "canvas_bg": "#101216",                       // colour behind transparent backgrounds
  "outputs": [
    {
      "name": "01-cover",
      "background": {"type": "image", "path": "bg/bg_studio.png", "dim": 0.15, "brightness": 1.0, "blur": 0},
      "glow":       {"cx": 0.5, "cy": 0.38, "rx": 0.42, "ry": 0.34, "color": "#4a2a66", "alpha": 0.55, "blur": 110},
      "layers": [
        {"cutout": "imgs/g02.png", "box": [215, 55, 595, 592], "thresh": 242,
         "height": 624, "cx": 540, "bottom": 998, "fade_bottom": 0.06,
         "shadow": {"cx": 0.5, "cy": 0.885, "w": 0.56, "h": 0.10, "alpha": 160, "blur": 18}}
      ],
      "texts": [
        {"text": "11cm 的周冠宇", "size": 82, "x": 90, "y": 110, "color": "#ffffff", "bold": true},
        {"text": "2024 年度版 · 黑盔紫镜", "size": 34, "x": 96, "y": 232, "color": "#cfd0d8"}
      ]
    }
  ]
}

Field notes
  background.type : "image" | "solid" | "gradient"   (gradient uses "colors": ["#top", "#bottom"])
  layer.box       : optional pre-crop of source image (l,t,r,b) before cutout
  layer.plain     : true = paste the cropped source as-is, no background removal
                    (use for box close-ups, transparent windows, full-bleed shots)
  layer.height    : rendered height in px; width follows aspect ratio
  layer.cx/bottom : centre-x and bottom-y on the canvas (or use "left"/"top")
  layer.shadow    : soft ground shadow drawn BEFORE the layer (cx/cy/w/h are canvas fractions)
  texts[]         : rendered AFTER layers; "font" may be a file name in --fonts-dir or a path;
                    "anchor" defaults to "la" (left-ascender); "\n" splits lines; optional
                    "bold": true, "stroke_width": 2, "stroke_fill": "#000000", "line_gap": 1.35

Requires: pillow, numpy.

Usage:
  python compose.py recipe.json [--out DIR] [--fonts-dir C:/Windows/Fonts] [--json]
"""
import argparse
import json
import os
import sys

try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
except Exception as exc:  # pragma: no cover
    print("ERROR: pillow + numpy required: %s" % exc, file=sys.stderr)
    raise SystemExit(2)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cutout import cutout  # noqa: E402

FONT_CANDIDATES_BOLD = ["msyhbd.ttc", "msyh.ttc", "NotoSansSC-VF.ttf", "simhei.ttf", "simsun.ttc"]
FONT_CANDIDATES_REGULAR = ["msyh.ttc", "msyhbd.ttc", "NotoSansSC-VF.ttf", "simsun.ttc"]


def hex_rgb(value, default=(0, 0, 0)):
    if not value:
        return default
    v = value.strip().lstrip("#")
    if len(v) == 3:
        v = "".join(c * 2 for c in v)
    try:
        return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))
    except Exception:
        return default


def cover_crop(im, W, H):
    scale = max(W / im.width, H / im.height)
    im = im.resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))), Image.LANCZOS)
    left = (im.width - W) // 2
    top = (im.height - H) // 2
    return im.crop((left, top, left + W, top + H))


def make_background(spec, W, H, base_dir, canvas_bg):
    spec = spec or {"type": "solid", "color": canvas_bg}
    kind = spec.get("type", "solid")
    if kind == "image":
        path = spec["path"]
        if not os.path.isabs(path):
            path = os.path.join(base_dir, path)
        bg = Image.open(path).convert("RGB")
        bg = cover_crop(bg, W, H)
        if spec.get("blur"):
            bg = bg.filter(ImageFilter.GaussianBlur(spec["blur"]))
        if spec.get("brightness") is not None:
            bg = ImageEnhance.Brightness(bg).enhance(float(spec["brightness"]))
        if spec.get("dim"):
            bg = Image.blend(bg, Image.new("RGB", (W, H), (0, 0, 0)), float(spec["dim"]))
        return bg
    if kind == "gradient":
        top = hex_rgb((spec.get("colors") or ["#202020", "#0c0c0c"])[0])
        bottom = hex_rgb((spec.get("colors") or ["#202020", "#0c0c0c"])[-1])
        ramp = np.linspace(0, 1, H)[:, None, None]
        arr = (np.array(top)[None, None, :] * (1 - ramp) + np.array(bottom)[None, None, :] * ramp)
        arr = np.repeat(arr, W, axis=1).astype(np.uint8)
        return Image.fromarray(arr, "RGB")
    return Image.new("RGB", (W, H), hex_rgb(spec.get("color") or canvas_bg))


def add_glow(canvas, glow):
    if not glow:
        return canvas
    W, H = canvas.size
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    cx, cy = glow.get("cx", 0.5) * W, glow.get("cy", 0.4) * H
    rx, ry = glow.get("rx", 0.4) * W, glow.get("ry", 0.35) * H
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=int(255 * float(glow.get("alpha", 0.5))))
    mask = mask.filter(ImageFilter.GaussianBlur(glow.get("blur", 100)))
    layer = Image.new("RGB", (W, H), hex_rgb(glow.get("color", "#404040")))
    # screen-like blend: lighten existing pixels with the glow colour
    return Image.composite(layer, canvas, mask.point(lambda v: v))


def add_shadow(canvas, shadow, W, H):
    if not shadow:
        return canvas
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    cx, cy = shadow.get("cx", 0.5) * W, shadow.get("cy", 0.88) * H
    w, h = shadow.get("w", 0.56) * W, shadow.get("h", 0.10) * H
    d.ellipse((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), fill=int(shadow.get("alpha", 150)))
    mask = mask.filter(ImageFilter.GaussianBlur(shadow.get("blur", 18)))
    dark = Image.new("RGB", (W, H), hex_rgb(shadow.get("color", "#000000")))
    return Image.composite(dark, canvas, mask)


def prepare_layer(spec, base_dir, W, H):
    src = spec["cutout"]
    if not os.path.isabs(src):
        src = os.path.join(base_dir, src)
    if spec.get("plain"):
        # rectangular pasted shot (box close-ups, full-bleed scenes): no background removal
        img = Image.open(src).convert("RGB")
        if spec.get("box"):
            img = img.crop(tuple(spec["box"]))
        img = img.convert("RGBA")
    else:
        img = cutout(src, box=tuple(spec["box"]) if spec.get("box") else None,
                     thresh=int(spec.get("thresh", 242)),
                     shadow_band=spec.get("shadow_band", 0.84) if spec.get("cutout_studio", True) else None,
                     erode=spec.get("erode", True))
    height = int(spec.get("height") or spec.get("width") or 0)
    if height:
        if spec.get("height"):
            r = height / img.height
        else:
            r = height / img.width
        img = img.resize((max(1, round(img.width * r)), max(1, round(img.height * r))), Image.LANCZOS)
    fade = spec.get("fade_bottom") or 0
    if fade:
        pix = int(img.height * float(fade))
        alpha = np.asarray(img.getchannel("A")).astype(np.float32)
        alpha[-pix:, :] *= np.linspace(1, 0, pix)[:, None]
        img.putalpha(Image.fromarray(alpha.astype(np.uint8)))
    return img


def resolve_font(fonts_dir, name, bold):
    candidates = [name] if name else (FONT_CANDIDATES_BOLD if bold else FONT_CANDIDATES_REGULAR)
    for c in candidates:
        path = c if os.path.isabs(c) else os.path.join(fonts_dir, c)
        if os.path.isfile(path):
            return path
    for c in FONT_CANDIDATES_BOLD + FONT_CANDIDATES_REGULAR:
        path = os.path.join(fonts_dir, c)
        if os.path.isfile(path):
            return path
    raise SystemExit("ERROR: no usable CJK font under %s (pass --fonts-dir)" % fonts_dir)


def draw_text_block(canvas, text_spec, fonts_dir):
    draw = ImageDraw.Draw(canvas)
    lines = str(text_spec["text"]).split("\n")
    size = int(text_spec.get("size", 48))
    font_path = resolve_font(fonts_dir, text_spec.get("font"), bool(text_spec.get("bold")))
    font = ImageFont.truetype(font_path, size)
    x, y = int(text_spec.get("x", 80)), int(text_spec.get("y", 80))
    color = hex_rgb(text_spec.get("color", "#ffffff"), (255, 255, 255))
    gap = float(text_spec.get("line_gap", 1.35)) * size
    anchor = text_spec.get("anchor", "la")
    stroke_w = int(text_spec.get("stroke_width", 0))
    stroke_fill = hex_rgb(text_spec.get("stroke_fill", "#000000"))
    for i, line in enumerate(lines):
        draw.text((x, y + i * gap), line, font=font, fill=color, anchor=anchor,
                  stroke_width=stroke_w, stroke_fill=stroke_fill if stroke_w else None)
    return canvas


def render(output, recipe, base_dir, out_dir, fonts_dir):
    W, H = recipe.get("size", [1080, 1440])
    canvas_bg = recipe.get("canvas_bg", "#101216")
    canvas = make_background(output.get("background"), W, H, base_dir, canvas_bg)
    if output.get("glow"):
        canvas = add_glow(canvas, output["glow"])

    for layer_spec in output.get("layers", []):
        if layer_spec.get("shadow"):
            canvas = add_shadow(canvas, layer_spec["shadow"], W, H)
        layer = prepare_layer(layer_spec, base_dir, W, H)
        if layer_spec.get("cx") is not None:
            x = int(layer_spec["cx"] - layer.width / 2)
        else:
            x = int(layer_spec.get("left", (W - layer.width) // 2))
        if layer_spec.get("bottom") is not None:
            y = int(layer_spec["bottom"] - layer.height)
        else:
            y = int(layer_spec.get("top", (H - layer.height) // 2))
        canvas.paste(layer, (x, y), layer)

    for text_spec in output.get("texts", []):
        canvas = draw_text_block(canvas, text_spec, fonts_dir)

    name = output.get("name") or "output"
    if not name.lower().endswith(".png"):
        name += ".png"
    dst = os.path.join(out_dir, name)
    canvas.save(dst)
    return dst


def main():
    ap = argparse.ArgumentParser(description="Render Xiaohongshu composites from a JSON recipe.")
    ap.add_argument("recipe")
    ap.add_argument("--out", default=None, help="output dir (default: recipe output_dir or ./out_imgs)")
    ap.add_argument("--fonts-dir", default=os.environ.get("XHS_FONTS_DIR", "C:/Windows/Fonts"))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    with open(args.recipe, "r", encoding="utf-8") as fh:
        recipe = json.load(fh)
    base_dir = os.path.dirname(os.path.abspath(args.recipe))
    out_dir = os.path.abspath(args.out or recipe.get("output_dir") or "out_imgs")
    os.makedirs(out_dir, exist_ok=True)

    written = []
    for output in recipe.get("outputs", []):
        dst = render(output, recipe, base_dir, out_dir, args.fonts_dir)
        with Image.open(dst) as im:
            written.append({"file": dst, "size": list(im.size)})
    if args.json:
        print(json.dumps({"written": written}, ensure_ascii=False))
    else:
        for w in written:
            print("wrote %s  %dx%d" % (w["file"], w["size"][0], w["size"][1]))


if __name__ == "__main__":
    main()
