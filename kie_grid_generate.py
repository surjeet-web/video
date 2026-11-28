import argparse
import json
import os
import sys
import time

import requests

API_BASE = "https://api.kie.ai/api/v1/jobs"
MODEL = "seedream/5-5-text-to-image"
CREDITS_PER_IMAGE = {"1K": 3.6, "1.5K": 3.6, "2K": None, "4K": None}


def get_key():
    key = os.environ.get("KIE_API_KEY", "").strip()
    if not key:
        sys.exit("ERROR: set KIE_API_KEY in your environment first (never paste it into chat).")
    return key


def grid_prompt(subject, rows, cols, style):
    n = rows * cols
    return (
        f"A perfectly aligned {rows}x{cols} grid contact sheet of {n} variations of: {subject}. "
        f"Each cell contains one centered subject, evenly spaced, identical cell size, "
        f"thin uniform white gutters between cells, no borders, no frames, no text, no labels, "
        f"no numbers, pure white background across the whole grid, commercial photorealistic "
        f"product photography, consistent studio lighting in every cell. Style: {style}."
    )


def create_task(key, prompt, size, aspect_ratio, output_format, callback=None):
    payload = {
        "model": MODEL,
        "input": {
            "prompt": prompt,
            "aspect_ratio": aspect_ratio,
            "size": size,
            "output_format": output_format,
            "background": "auto",
            "nsfw_checker": False,
        },
    }
    if callback:
        payload["callBackUrl"] = callback
    r = requests.post(
        f"{API_BASE}/createTask",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json=payload,
        timeout=60,
    )
    r.raise_for_status()
    data = r.json()
    if data.get("code") != 200:
        sys.exit(f"ERROR createTask: {json.dumps(data)}")
    return data["data"]["taskId"]


def poll_task(key, task_id, timeout=600, interval=5):
    deadline = time.time() + timeout
    while time.time() < deadline:
        r = requests.get(
            f"{API_BASE}/recordInfo",
            headers={"Authorization": f"Bearer {key}"},
            params={"taskId": task_id},
            timeout=60,
        )
        r.raise_for_status()
        data = r.json()
        if data.get("code") != 200:
            sys.exit(f"ERROR recordInfo: {json.dumps(data)}")
        info = data["data"]
        state = info.get("state")
        if state == "success":
            urls = json.loads(info["resultJson"])["resultUrls"]
            return urls
        if state == "fail":
            sys.exit(f"Task failed: {info.get('failMsg')}")
        time.sleep(interval)
    sys.exit("ERROR: task timed out")


def download(url, path):
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    with open(path, "wb") as f:
        f.write(r.content)


def main():
    p = argparse.ArgumentParser(description="Generate a grid image via KIE seedream and download it.")
    p.add_argument("--subject", required=True, help="What to generate, e.g. 'glass serum bottle on white stand'")
    p.add_argument("--grid", default="4x4", help="Grid like 4x4 or 5x5 (default 4x4)")
    p.add_argument("--size", default="1K", choices=["1K", "1.5K", "2K", "4K"], help="1K/1.5K cost 3.6 credits ($0.018) per image")
    p.add_argument("--aspect", default="1:1")
    p.add_argument("--style", default="premium skincare e-commerce, soft studio light, pure white background")
    p.add_argument("--out", default="./kie_out")
    p.add_argument("--runs", type=int, default=1, help="How many grid images to generate")
    p.add_argument("--callback", default=None, help="Optional callBackUrl")
    p.add_argument("--max-credits", type=float, default=None, help="Hard cap: refuse to run if total cost exceeds this many credits")
    args = p.parse_args()

    rows, cols = (int(x) for x in args.grid.lower().split("x"))
    cells = rows * cols
    key = get_key()
    os.makedirs(args.out, exist_ok=True)

    per_image = CREDITS_PER_IMAGE.get(args.size)
    if per_image:
        total = args.runs * per_image
        print(f"Pricing: size {args.size} = {per_image} credits/image (${per_image / 200:.3f}); "
              f"1 grid = {cells} cells; {args.runs} run(s) total {total:.1f} credits (${total / 200:.3f}).")
        if args.max_credits is not None and total > args.max_credits:
            sys.exit(f"ERROR: {args.runs} run(s) x {per_image} = {total:.1f} credits exceeds --max-credits {args.max_credits}. "
                     f"Max runs at this size: {int(args.max_credits // per_image)}.")
    elif args.max_credits is not None:
        sys.exit(f"ERROR: unknown credit price for size {args.size}; refusing to run with a cap set.")

    prompt = grid_prompt(args.subject, rows, cols, args.style)
    print(f"Prompt: {prompt}\n")

    for i in range(args.runs):
        task_id = create_task(key, prompt, args.size, args.aspect, "png", args.callback)
        print(f"[{i + 1}/{args.runs}] taskId={task_id} — polling...")
        urls = poll_task(key, task_id)
        for j, url in enumerate(urls):
            path = os.path.join(args.out, f"grid_{args.grid}_run{i + 1}_{j + 1}.png")
            download(url, path)
            print(f"  saved {path}")


if __name__ == "__main__":
    main()
