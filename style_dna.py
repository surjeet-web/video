import argparse
import json
import os

import cv2
import numpy as np


def analyze(path, k=6):
    img = cv2.imread(path)
    h, w = img.shape[:2]
    small = cv2.resize(img, (256, max(1, int(256 * h / w))))
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    data = small.reshape(-1, 3).astype(np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    _, labels, centers = cv2.kmeans(data, k, None, criteria, 5, cv2.KMEANS_PP_CENTERS)
    counts = np.bincount(labels.flatten(), minlength=k)
    order = np.argsort(-counts)
    palette = []
    for i in order:
        b, g, r = centers[i]
        palette.append({"hex": f"#{int(r):02X}{int(g):02X}{int(b):02X}", "share": round(float(counts[i]) / counts.sum(), 3)})
    return {
        "file": os.path.basename(path),
        "size": [w, h],
        "palette": palette,
        "mean_saturation_0_255": round(float(hsv[:, :, 1].mean()), 1),
        "mean_value_0_255": round(float(hsv[:, :, 2].mean()), 1),
        "contrast_std": round(float(gray.std()), 1),
        "mean_hue_deg": round(float(hsv[:, :, 0].mean() * 2), 1),
    }


def main():
    p = argparse.ArgumentParser(description="Extract quantitative style DNA from a reference image.")
    p.add_argument("images", nargs="+")
    p.add_argument("--out", default="./style_dna.json")
    args = p.parse_args()
    results = [analyze(f) for f in args.images]
    with open(args.out, "w") as f:
        json.dump(results, f, indent=2)
    for r in results:
        print(f"== {r['file']} {r['size'][0]}x{r['size'][1]}")
        print(f"   sat {r['mean_saturation_0_255']} | val {r['mean_value_0_255']} | contrast {r['contrast_std']} | hue {r['mean_hue_deg']}")
        print("   palette: " + " ".join(f"{c['hex']}({c['share']})" for c in r["palette"][:6]))
    print(f"saved {args.out}")


if __name__ == "__main__":
    main()
