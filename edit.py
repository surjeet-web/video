import json
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 960, 540
HALF = W // 2
FPS = 10
DUR = 12
OUT_FRAMES = "/workspace/edit_frames"
CREAM = (213, 192, 182)

EU = "/workspace/assets_europe1950"
IN = "/workspace/assets_mosaic"
LEFT_HALF = "/workspace/assets_mosaic/then_LEFT_1950_europe.png"
RIGHT_HALF = "/workspace/assets_mosaic/then_RIGHT_2026_india.png"

EU_PAN = ["r01c03", "r03c04", "r04c03"]
IN_PAN = ["r01c04", "r03c04", "r05c05"]
EU_HERO = "r03c04"
IN_HERO = "r03c04"


def tile(folder, label):
    for f in os.listdir(folder):
        if f.startswith("ASSET_") and f.endswith(label + ".png"):
            return Image.open(os.path.join(folder, f)).convert("RGB")
    raise FileNotFoundError(label)


def cover(img, w, h, scale=1.0):
    iw, ih = img.size
    s = max(w / iw, h / ih) * scale
    img = img.resize((max(w, int(iw * s)), max(h, int(ih * s))), Image.LANCZOS)
    iw, ih = img.size
    return img.crop(((iw - w) // 2, (ih - h) // 2, (iw + w) // 2, (ih + h) // 2))


def ease(t):
    return t * t * (3 - 2 * t)


def font(size):
    return ImageFont.load_default(size=size)


def text_band(draw, cx, text):
    f = font(26)
    bbox = draw.textbbox((0, 0), text, font=f)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x, y = cx - tw // 2, H - 62
    draw.rectangle((x - 18, y - 10, x + tw + 18, y + th + 12), fill=(12, 8, 6, 130))
    draw.text((x, y), text, font=f, fill=CREAM)


def frame(t):
    img = Image.new("RGB", (W, H))
    if t < 3:
        s = 1.0 + 0.07 * (t / 3)
        img.paste(cover(Image.open(LEFT_HALF), HALF, H, s), (0, 0))
        img.paste(cover(Image.open(RIGHT_HALF), HALF, H, s), (HALF, 0))
    elif t < 6:
        p = ease((t - 3) / 3)
        strip_l = Image.new("RGB", (3 * H, H))
        strip_r = Image.new("RGB", (3 * H, H))
        for i, lab in enumerate(EU_PAN):
            strip_l.paste(cover(tile(EU, lab), H, H), (i * H, 0))
        for i, lab in enumerate(IN_PAN):
            strip_r.paste(cover(tile(IN, lab), H, H), (i * H, 0))
        x = int(p * (2 * H))
        img.paste(strip_l.crop((x, 0, x + HALF, H)), (0, 0))
        img.paste(strip_r.crop((x, 0, x + HALF, H)), (HALF, 0))
    elif t < 9:
        s = 1.0 + 0.06 * ((t - 6) / 3)
        img.paste(cover(tile(EU, EU_HERO), HALF, H, s), (0, 0))
        img.paste(cover(tile(IN, IN_HERO), HALF, H, s), (HALF, 0))
    else:
        s = 1.07 - 0.07 * ((t - 9) / 3)
        img.paste(cover(Image.open(LEFT_HALF), HALF, H, s), (0, 0))
        img.paste(cover(Image.open(RIGHT_HALF), HALF, H, s), (HALF, 0))
        a = min(1.0, (t - 9) / 1.5)
        overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        text_band(od, HALF // 2, "Then we rebuilt.")
        text_band(od, HALF + HALF // 2, "Now we build.")
        img = Image.alpha_composite(img.convert("RGBA"), overlay)
        img = img.convert("RGB")
    d = ImageDraw.Draw(img)
    d.line((HALF, 0, HALF, H), fill=(213, 192, 182), width=2)
    return img


def main():
    os.makedirs(OUT_FRAMES, exist_ok=True)
    n = DUR * FPS
    frames = [frame(i / FPS) for i in range(n)]
    fade = 6
    merged = []
    bounds = [3 * FPS, 6 * FPS, 9 * FPS]
    for i in range(n):
        if any(0 < i - b < fade for b in bounds):
            b = max(b for b in bounds if 0 < i - b < fade)
            a = frames[b - 1]
            c = frames[i]
            w = (i - b + 1) / fade
            merged.append(Image.blend(a, c, w))
        else:
            merged.append(frames[i])
    for i, f in enumerate(merged):
        f.save(f"{OUT_FRAMES}/f{i:04d}.png")
    merged[-1].save("/workspace/then_and_now_poster.png")
    gif_frames = [f.convert("P", palette=Image.ADAPTIVE, colors=128) for f in merged]
    gif_frames[0].save("/workspace/then_and_now_edit.gif", save_all=True, append_images=gif_frames[1:], duration=int(1000 / FPS), loop=0, optimize=True)
    print(f"rendered {len(merged)} frames -> {OUT_FRAMES}, poster + gif saved")


if __name__ == "__main__":
    main()
