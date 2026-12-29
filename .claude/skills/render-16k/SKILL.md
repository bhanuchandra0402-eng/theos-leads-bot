---
name: render-16k
description: Produce 16K (15360x8640) ultra-high-resolution images that stay sharp on a 100-inch TV or other very large screen, plus 4K/8K files matched to the TV's real panel. Use whenever someone wants an image, 3D or interior render, photo, poster, slide, floor plan, SVG or HTML page in 16K, 8K or 4K, wants to upscale or enlarge a picture without blur or pixelation, or is preparing visuals for a big TV, video wall, showroom or client presentation, even if they only say "make it high resolution", "HD quality" or "it looks blurry on the TV".
---

# Render 16K

"High pixelated" in a request like this means a high pixel count, not a blocky look.

Two facts decide the result:

- **Pixels must come from somewhere.** Drawing at 16K gives real detail. Enlarging a finished
  picture gives plausible detail. So always use the earliest source available: the 3D scene, SVG,
  HTML or PDF rather than a screenshot or export of it.
- **The TV sets the ceiling.** 100-inch TVs have 4K or, rarely, 8K panels, and no mainstream one has 16K.
  The 16K file is the master, for zooming, cropping, print and future screens. On the TV, show the file made
  for its panel: many TVs refuse a 16K file or shrink it badly.
  Say this to the user in a sentence; don't let them expect 16K to be visible on a 4K panel.

## Pick the route

| Source | Route |
|---|---|
| HTML, SVG, chart, slide, or a design you are creating | `page`: draws natively at 16K, with perfect text and lines |
| PDF | `pdftoppm -png -singlefile -scale-to-x 15360 -scale-to-y -1 in.pdf page`, then `image page.png` |
| 3D scene still available (Blender, SketchUp, V-Ray, Lumion...) | Read `references/3d-renders.md`; render at 8K or more, then `image` |
| Photo, finished render, AI-generated picture | `image` |
| Picture with important small text | Rebuild the text in HTML over the enlarged picture, then `page`. AI enlargement warps small letters. |

If the only source is a small or screenshotted picture, ask whether an original exists, but
carry on with what you have.

## Run

Needs Python 3 with `numpy pillow onnxruntime` (`python3 -m pip install numpy pillow onnxruntime`,
in a virtual environment if the system refuses). `page` also needs Node with Playwright and Chromium.
No GPU or model download is needed; the models are bundled.

```bash
python3 scripts/render16k.py check photo.jpg                 # real detail vs. pixel count
python3 scripts/render16k.py image photo.jpg -o out/         # enlarge
python3 scripts/render16k.py page  slide.html -o out/        # draw natively
```

Paths are relative to this skill's folder. A photo or render takes about 2 to 4 minutes on 4 CPU cores,
so run `image` in the background or with a timeout of 10 minutes or more. Allow about 5 GB of memory.

Options that matter:

- `--ai clean` (default) keeps texture and exact colour. Use it for renders and good photos.
  `--ai compressed` removes JPEG blocks and noise but smooths fine texture. Use it for WhatsApp images,
  screenshots and heavily compressed files. If unsure, look at the source at 100%.
- `--fit contain` (default) adds bars when the picture is not 16:9 (under 1% off is trimmed). `--fit cover` crops to fill; it loses
  content, so check that nothing important is at the edges.
- `--tv 4k`, `--tv 8k` or `--tv 4k,8k` (default) selects the panel files.
- `--format png` (default), `tif` or `jpg` sets the master format.
- `page --width 1920` is the layout width in CSS pixels. Design pages as 1920x1080 and embed photos at
  the largest size available; the tool warns about pictures that will look soft.

## Outputs

- `NAME_16k_master.png`: 15360x8640, lossless, often 100-300 MB.
- `NAME_tv_4k.jpg` and `NAME_tv_8k.jpg`: shrunk from the master, which also smooths jagged edges.
- `NAME_proof.png` (`image` only): source beside result at actual pixels.

## Check before delivering

1. Open the proof (or, for `page`, a few 1:1 crops of the master). Look for warped faces, letters, logos
   and repeating patterns, invented texture, halos and colour changes. A correct pixel count does not
   prove quality.
2. Read the printed `faithfulness` figure. A low one (under 35 dB with `clean`, 25 with `compressed`) means
   colours or shapes drifted from the source. A high one does not rule out invented fine detail, because it
   compares only at the source's size. That is what the proof is for.
3. If faces or text are damaged, rerun with `--ai off` and accept some softness, or find a better source.
4. Never open the master itself as an image in the conversation; crop or shrink it first.

Don't add sharpening afterwards. TVs sharpen too, and the two together cause halos on a large screen.

## Tell the user

Give the file to use on the TV first, then the master, and state plainly what was drawn natively and what
was enlarged by AI. Include these TV settings, because they often matter more than the file:

- Use USB or an HDMI computer set to the panel's native resolution. Casting and chat apps recompress images.
- Picture size: "Just Scan", "Screen Fit" or "Original", so the TV does not crop and rescale.
- Filmmaker, Movie or PC mode, with Sharpness at its neutral setting and noise reduction off.
- If the TV will not open a file, resave it as an ordinary 4:2:0 JPEG at the same size.

On a 100-inch screen a viewer with 20/20 sight stops seeing 4K pixels at about 2 m, 8K at 1 m and 16K at 0.5 m.
From a normal seat, a good 4K file is already as sharp as the eye can see.
