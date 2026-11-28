# Then & Now — Europe 1950 / India 2026

AI image pipeline + edit for the diptych "Then we rebuilt. / Now we build."

## Tools
- `kie_grid_generate.py` — KIE seedream grid generation. Key from `KIE_API_KEY` env only. `--max-credits` hard cap. 1K/1.5K = 3.6 credits ($0.018)/image.
- `grid_to_assets.py` — slice an NxM grid image into per-cell assets. `--no-alpha` for full-bleed photo tiles; default auto cutout (floodfill/grabcut/rembg) for product-on-solid-bg.
- `style_dna.py` — extract palette/contrast/saturation style DNA from any reference.
- `edit.py` — renders the 12s diptych edit (960x540 GIF + frames + poster) from the sliced tiles.

## Assets
- `assets/assets_europe1950/` — 25 tiles + manifest (from 5x5 1950 grid)
- `assets/assets_mosaic/` — 25 India-2026 tiles + diptych halves + manifest
- `assets/assets_transparent/` — 6 rembg RGBA hero cutouts
- `refs/` — original reference images
- `then_and_now_edit.gif`, `then_and_now_poster.png` — rendered edit
- `style_dna.json`, `style_dna_europe.json` — measured palettes

## Security
Never commit or paste API keys. `KIE_API_KEY` is read from the environment only. Keys posted in chat are revoked.
