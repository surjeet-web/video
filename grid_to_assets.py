import argparse
import json
import os

import cv2
import numpy as np
from PIL import Image


def detect_background(img_bgr):
    h, w = img_bgr.shape[:2]
    corners = np.concatenate([
        img_bgr[:20, :20].reshape(-1, 3),
        img_bgr[:20, -20:].reshape(-1, 3),
        img_bgr[-20:, :20].reshape(-1, 3),
        img_bgr[-20:, -20:].reshape(-1, 3),
    ])
    return np.median(corners, axis=0)


def is_bg_row(row, bg, tol):
    return bool(np.all(np.abs(row.astype(int) - bg.astype(int)).max(axis=1) <= tol))


def find_cells(img_bgr, rows, cols, tol=12):
    bg = detect_background(img_bgr)
    h, w = img_bgr.shape[:2]
    col_bg = [is_bg_row(img_bgr[:, x], bg, tol) for x in range(w)]
    row_bg = [is_bg_row(img_bgr[y, :], bg, tol) for y in range(h)]

    def segments(flags, size):
        segs, start = [], None
        for i, f in enumerate(flags):
            if not f and start is None:
                start = i
            if f and start is not None:
                segs.append([start, i - 1])
                start = None
        if start is not None:
            segs.append([start, size - 1])
        return [s for s in segs if s[1] - s[0] > 20]

    def expand(segs, size):
        out = []
        for i, (a, b) in enumerate(segs):
            left = 0 if i == 0 else (segs[i - 1][1] + a) // 2
            right = size - 1 if i == len(segs) - 1 else (b + segs[i + 1][0]) // 2
            out.append((left, right))
        return out

    x_segs = segments(col_bg, w)
    y_segs = segments(row_bg, h)

    if len(x_segs) == cols and len(y_segs) == rows:
        xs = expand(x_segs, w)
        ys = expand(y_segs, h)
        return [(x0, y0, x1 - x0 + 1, y1 - y0 + 1) for y0, y1 in ys for x0, x1 in xs]

    cw, ch = w // cols, h // rows
    return [(c * cw, r * ch, cw, ch) for r in range(rows) for c in range(cols)]


def remove_bg_grabcut(cell_bgr):
    h, w = cell_bgr.shape[:2]
    mask = np.full((h, w), cv2.GC_PR_FGD, np.uint8)
    m = max(2, min(h, w) // 25)
    mask[:m, :] = cv2.GC_BGD
    mask[-m:, :] = cv2.GC_BGD
    mask[:, :m] = cv2.GC_BGD
    mask[:, -m:] = cv2.GC_BGD
    bgd = np.zeros((1, 65), np.float64)
    fgd = np.zeros((1, 65), np.float64)
    try:
        cv2.grabCut(cell_bgr, mask, None, bgd, fgd, 5, cv2.GC_INIT_WITH_MASK)
    except cv2.error:
        pass
    alpha = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    alpha = cv2.GaussianBlur(alpha, (3, 3), 0)
    return alpha


def remove_bg_floodfill(cell_bgr, bg, tol=24):
    h, w = cell_bgr.shape[:2]
    mask = np.zeros((h + 2, w + 2), np.uint8)
    ff = cell_bgr.copy()
    seeds = [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, 0), (w // 2, h - 1), (0, h // 2), (w - 1, h // 2)]
    for sx, sy in seeds:
        if mask[sy + 1, sx + 1] == 0:
            cv2.floodFill(ff, mask, (sx, sy), (0, 0, 0), loDiff=(tol, tol, tol), upDiff=(tol, tol, tol))
    alpha = np.where(mask[1:-1, 1:-1] == 0, 255, 0).astype(np.uint8)
    return cv2.GaussianBlur(alpha, (3, 3), 0)


def remove_bg_rembg(cell_pil):
    from rembg import remove
    out = remove(cell_pil)
    return np.array(out.split()[-1])


def trim_to_content(rgba, pad_frac=0.04):
    a = rgba[:, :, 3]
    ys, xs = np.where(a > 8)
    if len(xs) == 0:
        return rgba
    h, w = a.shape
    pad = int(min(h, w) * pad_frac)
    x0, x1 = max(0, xs.min() - pad), min(w, xs.max() + pad + 1)
    y0, y1 = max(0, ys.min() - pad), min(h, ys.max() + pad + 1)
    return rgba[y0:y1, x0:x1]


def border_bg_fraction(img_bgr, bg, tol=12):
    h, w = img_bgr.shape[:2]
    border = np.concatenate([
        img_bgr[0, :], img_bgr[-1, :], img_bgr[:, 0], img_bgr[:, -1],
    ]).astype(int)
    return float(np.mean(np.abs(border - bg.astype(int)).max(axis=1) <= tol))


def main():
    p = argparse.ArgumentParser(description="Slice a grid image into per-cell transparent PNG assets.")
    p.add_argument("image", help="Grid image (e.g. 4x4 or 5x5 contact sheet)")
    p.add_argument("--rows", type=int, required=True)
    p.add_argument("--cols", type=int, required=True)
    p.add_argument("--out", default="./assets_out")
    p.add_argument("--method", default="auto", choices=["auto", "grabcut", "floodfill", "rembg"])
    p.add_argument("--inset", type=float, default=0.02, help="Fraction of cell to trim from each edge before bg removal")
    p.add_argument("--no-alpha", action="store_true", help="Just slice cells, keep full-bleed photos (no background removal, no trim)")
    args = p.parse_args()

    img = cv2.imread(args.image, cv2.IMREAD_COLOR)
    if img is None:
        raise SystemExit(f"cannot read {args.image}")
    os.makedirs(args.out, exist_ok=True)

    cells = find_cells(img, args.rows, args.cols)
    base = os.path.splitext(os.path.basename(args.image))[0]
    bg = detect_background(img)
    manifest = {"source": args.image, "grid": f"{args.rows}x{args.cols}", "assets": []}

    for idx, (x, y, w, h) in enumerate(cells):
        r, c = divmod(idx, args.cols)
        ix, iy = int(w * args.inset), int(h * args.inset)
        cell = img[y + iy:y + h - iy, x + ix:x + w - ix]

        method = args.method
        if args.no_alpha:
            method = "none"
            rgba = cv2.cvtColor(cell, cv2.COLOR_BGR2RGBA)
            rgba[:, :, 3] = 255
            name = f"ASSET_{base}_r{r + 1:02d}c{c + 1:02d}.png"
            path = os.path.join(args.out, name)
            cv2.imwrite(path, rgba)
            manifest["assets"].append({"file": name, "row": r + 1, "col": c + 1,
                                       "size": [int(rgba.shape[1]), int(rgba.shape[0])], "method": method})
            print(f"{name}  {rgba.shape[1]}x{rgba.shape[0]}  (sliced, full-bleed)")
            continue
        if method == "auto":
            if border_bg_fraction(cell, bg) > 0.5:
                method = "floodfill"
            else:
                try:
                    import rembg  # noqa: F401
                    method = "rembg"
                except ImportError:
                    method = "grabcut"

        if method == "rembg":
            alpha = remove_bg_rembg(Image.fromarray(cv2.cvtColor(cell, cv2.COLOR_BGR2RGB)))
        elif method == "floodfill":
            alpha = remove_bg_floodfill(cell, bg)
        else:
            alpha = remove_bg_grabcut(cell)
            if border_bg_fraction(cell, bg) > 0.5 and alpha[alpha.shape[0] // 2, alpha.shape[1] // 2] < 128:
                method = "floodfill"
                alpha = remove_bg_floodfill(cell, bg)

        rgba = cv2.cvtColor(cell, cv2.COLOR_BGR2RGBA)
        rgba[:, :, 3] = alpha
        rgba = trim_to_content(rgba)

        name = f"ASSET_{base}_r{r + 1:02d}c{c + 1:02d}.png"
        path = os.path.join(args.out, name)
        cv2.imwrite(path, rgba)
        manifest["assets"].append({
            "file": name,
            "row": r + 1,
            "col": c + 1,
            "size": [int(rgba.shape[1]), int(rgba.shape[0])],
            "method": method,
        })
        print(f"{name}  {rgba.shape[1]}x{rgba.shape[0]}  ({method})")

    with open(os.path.join(args.out, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"\n{len(cells)} assets -> {args.out}/manifest.json")


if __name__ == "__main__":
    main()
