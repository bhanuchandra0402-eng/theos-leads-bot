#!/usr/bin/env python3
"""Make a 16K (15360x8640) master plus files matched to a large TV's real panel.

  render16k.py image photo.jpg -o out/            enlarge a photo or 3D render
  render16k.py page  slide.html -o out/           draw HTML/SVG natively at 16K
  render16k.py check picture.png                  how much real detail is in a file?
"""
import argparse, io, math, os, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms, ImageOps

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
SIZE_16K = (15360, 8640)
PANELS = {"4k": (3840, 2160), "8k": (7680, 4320)}
LANCZOS, BICUBIC, BOX = Image.LANCZOS, Image.BICUBIC, Image.BOX
Image.MAX_IMAGE_PIXELS = 1_000_000_000  # 16K is 133 MP; Pillow's default warns at 89 MP
SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))


def say(msg):
    print(msg, flush=True)


def load(path, background="black"):
    """Open as upright 8-bit sRGB, flattening any transparency."""
    im = Image.open(path)
    if im.mode.startswith(("I", "F")):
        sys.exit(f"{path}: {im.mode} pixels are not supported. Export it as 8-bit RGB first.")
    icc = im.info.get("icc_profile")
    im = ImageOps.exif_transpose(im)
    if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info:
        rgba = im.convert("RGBA")
        im = Image.new("RGB", im.size, background)
        im.paste(rgba, mask=rgba.getchannel("A"))
    if icc and im.mode in ("RGB", "CMYK", "L"):
        try:
            im = ImageCms.profileToProfile(im, io.BytesIO(icc), SRGB, outputMode="RGB")
        except ImageCms.PyCMSError as e:
            say(f"warning: colour profile ignored ({e})")
    return im.convert("RGB")


# ---------------------------------------------------------------- upscaling

def resize_f(a, size, how):
    """Resize a float HxWx3 array to (width, height)."""
    return np.stack([np.asarray(Image.fromarray(a[..., c]).resize(size, how))
                     for c in range(3)], -1)


def ai_resize(im, W, H, session, exact, core=480, pad=48):
    """Enlarge by about 4x per side.

    Each target tile is produced from a source tile with `pad` pixels of extra
    context (more than the network can see), so tiles meet without seams.
    The network drifts in colour and tone, so its result is corrected against
    the source: at every scale when `exact`, else only broad colour, because an
    exact match to a compressed source would restore its artefacts.
    """
    w, h = im.size
    src = np.pad(np.asarray(im), ((pad, pad + 16), (pad, pad + 16), (0, 0)), "symmetric")
    nx, ny = math.ceil(w / core), math.ceil(h / core)
    xs = [round(i * W / nx) for i in range(nx + 1)]
    ys = [round(i * H / ny) for i in range(ny + 1)]
    out = Image.new("RGB", (W, H))
    start = shown = time.time()

    def span(a, b, scale):      # source range for target a..b, on an 8 px grid
        lo, hi = a / scale, b / scale
        i0 = math.floor(lo / 8) * 8
        i1 = math.ceil(hi / 8) * 8 + 2 * pad
        return i0, i1, (lo + pad - i0) * 4, (hi + pad - i0) * 4

    def make(i, j):
        y0, y1, by0, by1 = span(ys[j], ys[j + 1], H / h)
        x0, x1, bx0, bx1 = span(xs[i], xs[i + 1], W / w)
        tile = src[y0:y1, x0:x1].astype("f4")
        th, tw = tile.shape[:2]
        big = session.run(None, {"x": tile.transpose(2, 0, 1)[None] / 255})[0][0]
        big = np.ascontiguousarray(big.transpose(1, 2, 0)) * 255
        err = tile - resize_f(big, (tw, th), BICUBIC)
        if not exact:
            err = resize_f(err, (tw // 8, th // 8), BOX)
        big += resize_f(err, (tw * 4, th * 4), BICUBIC)
        big = Image.fromarray(big.clip(0, 255).round().astype("u1"))
        size = (xs[i + 1] - xs[i], ys[j + 1] - ys[j])
        return (xs[i], ys[j]), big.resize(size, LANCZOS, box=(bx0, by0, bx1, by1))

    # One thread per tile (the session itself is single-threaded) keeps every core
    # busy; the cap bounds memory at roughly 0.5 GB per worker.
    with ThreadPoolExecutor(min(os.cpu_count() or 1, 8)) as pool:
        jobs = [pool.submit(make, i, j) for j in range(ny) for i in range(nx)]
        for n, job in enumerate(as_completed(jobs), 1):
            at, piece = job.result()
            out.paste(piece, at)
            if time.time() - shown > 15:
                shown = time.time()
                say(f"  {100 * n // len(jobs)}%  ({shown - start:.0f}s)")
    return out


def enlarge(im, W, H, mode):
    scale = max(W / im.width, H / im.height)
    if scale <= 1.25 or mode == "off":
        say(f"resampling {im.width}x{im.height} -> {W}x{H} (no AI)")
        return im.resize((W, H), LANCZOS)
    try:
        import onnxruntime as ort
    except ImportError:
        sys.exit("AI enlargement needs onnxruntime:  python3 -m pip install onnxruntime\n"
                 "(or pass --ai off for plain resampling, which will look soft)")
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    session = ort.InferenceSession(str(ASSETS / f"upscale-{mode}.onnx"), opts,
                                   providers=["CPUExecutionProvider"])
    steps, s = [(W, H)], scale
    while s > 5.5:      # a pass adds 4x; a small remainder is not worth another pass
        steps.insert(0, (math.ceil(steps[0][0] / 4), math.ceil(steps[0][1] / 4)))
        s /= 4
    for k, (a, b) in enumerate(steps, 1):
        say(f"AI pass {k}/{len(steps)}: {im.width}x{im.height} -> {a}x{b}")
        # Compression artefacts are gone after pass 1, so later passes are 'exact'.
        im = ai_resize(im, a, b, session, exact=mode == "clean" or k > 1)
    return im


# ---------------------------------------------------------------- framing

def crop_cover(im, W, H):
    k = min(im.width / W, im.height / H)
    w, h = round(W * k), round(H * k)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def inside(im, W, H):
    k = min(W / im.width, H / im.height)
    return round(im.width * k), round(im.height * k)


def on_canvas(im, W, H, background):
    if im.size == (W, H):
        return im
    c = Image.new("RGB", (W, H), background)
    c.paste(im, ((W - im.width) // 2, (H - im.height) // 2))
    return c


# ---------------------------------------------------------------- output

def write(im, path):
    icc = SRGB.tobytes()
    if path.suffix == ".jpg":          # baseline 4:4:4: sharp colour edges, TV-readable
        im.save(path, quality=95, subsampling=0, icc_profile=icc)
    elif path.suffix == ".tif":
        im.save(path, compression="tiff_lzw", icc_profile=icc)
    else:
        im.save(path, compress_level=3, icc_profile=icc)
    got = Image.open(path).size
    if got != im.size:
        sys.exit(f"{path} was written as {got}, expected {im.size}")
    say(f"wrote {path}  {got[0]}x{got[1]}  {path.stat().st_size / 1e6:.0f} MB")


def deliver(master, a, stem):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    write(master, out / f"{stem}_16k_master.{a.format}")
    for p in a.tv:
        write(master.resize(PANELS[p], LANCZOS), out / f"{stem}_tv_{p}.jpg")


def proof(src, art, path):
    """Source (left) against result (right), at 1:1 master pixels, busiest spots."""
    w, h = 800, 450
    k = art.width / src.width
    small = np.asarray(art.convert("L").resize((max(1, art.width // 32), max(1, art.height // 32)), BOX), "f4")
    gy, gx = np.gradient(small) if min(small.shape) > 1 else (small, small)
    busy = np.hypot(gx, gy)
    sheet = Image.new("RGB", (2 * w + 10, 3 * h + 20), "white")
    third = busy.shape[1] // 3
    for r in range(3):
        part = busy[:, r * third:(r + 1) * third]
        y, x = np.unravel_index(part.argmax(), part.shape)
        x = int(min(max((x + r * third) * 32 - w // 2, 0), art.width - w))
        y = int(min(max(y * 32 - h // 2, 0), art.height - h))
        left = src.resize((w, h), BICUBIC, box=(x / k, y / k, min((x + w) / k, src.width), min((y + h) / k, src.height)))
        sheet.paste(left, (0, r * (h + 10)))
        sheet.paste(art.crop((x, y, x + w, y + h)), (w + 10, r * (h + 10)))
    sheet.save(path)
    say(f"wrote {path}  (left: source, right: result; look at it before delivering)")


def psnr(a, b):
    mse = np.mean((np.asarray(a, "f4") - np.asarray(b, "f4")) ** 2)
    return 99.0 if mse == 0 else 10 * math.log10(255 ** 2 / mse)


# ---------------------------------------------------------------- commands

def cmd_image(a):
    im = load(a.input, a.background)
    W, H = SIZE_16K
    say(f"source {im.width}x{im.height}")
    nearly = abs(im.width / im.height / (W / H) - 1) < 0.01   # trim a sliver, not hairline bars
    if a.fit == "cover" or nearly:
        im = crop_cover(im, W, H)
        size = (W, H)
    else:
        size = inside(im, W, H)
        if size != (W, H):
            say(f"not 16:9: picture fills {size[0]}x{size[1]}, rest is {a.background} (--fit cover crops instead)")
    need = size[0] / im.width
    if need > 8:
        say(f"warning: {need:.0f}x enlargement; most fine detail will be invented. Ask for a larger original.")
    art = enlarge(im, *size, a.ai)
    match = psnr(im, art.resize(im.size, BICUBIC)) if need > 1 else None
    if match:
        say(f"faithfulness: {match:.1f} dB when shrunk back to source size "
            "(expect 35+ with clean, 25+ with compressed)")
    deliver(on_canvas(art, W, H, a.background), a, Path(a.input).stem)
    proof(im, art, Path(a.out) / f"{Path(a.input).stem}_proof.png")


def cmd_page(a):
    if not shutil.which("node"):
        sys.exit("page mode needs Node.js and Playwright (npm i playwright && npx playwright install chromium)")
    W, H = SIZE_16K
    with tempfile.TemporaryDirectory() as tmp:
        done = subprocess.run(["node", str(HERE / "capture_page.cjs"), a.input, tmp,
                               str(a.width), str(W), str(H), str(a.wait)])
        if done.returncode:
            sys.exit("page capture failed (see the message above)")
        master = Image.new("RGB", (W, H))
        for t in Path(tmp).glob("*.png"):
            x, y = map(int, t.stem.split("_"))
            tile = Image.open(t).convert("RGB")
            if tile.size != (W // 8, H // 8):
                sys.exit(f"tile {t.name} is {tile.size}, expected {(W // 8, H // 8)}")
            master.paste(tile, (x, y))
    stem = Path(a.input.split("?")[0].rstrip("/")).stem or "page"
    deliver(master, a, stem)


def cmd_check(a):
    im = load(a.input)
    w, h = im.size
    say(f"{a.input}: {w}x{h} ({w * h / 1e6:.0f} MP)")
    # What is lost by shrinking and re-enlarging? Nothing lost = no real detail there.
    n = min(1024, w // 8 * 8, h // 8 * 8)
    spots = {(int((w - n) * u), int((h - n) * v)) for u in (0, .5, 1) for v in (0, .5, 1)}
    real = 1
    for f in (2, 4, 8):
        loss = 0
        for x, y in spots:
            c = im.crop((x, y, x + n, y + n)).convert("L")
            back = c.resize((n // f, n // f), LANCZOS).resize((n, n), LANCZOS)
            d = np.abs(np.asarray(c, "f4") - np.asarray(back, "f4"))
            loss = max(loss, float(np.percentile(d, 99)))
        say(f"  detail lost at 1/{f} size: {loss:.1f} levels")
        if loss < 4:
            real = f
    say(f"  carries detail worth about {w // real}x{h // real}"
        + ("" if real == 1 else "  <- soft, or enlarged from something smaller"))
    ppi = a.inches / math.hypot(16, 9) * 16
    say(f"on a {a.inches:g}-inch 16:9 screen, 20/20 eyes stop seeing pixels beyond:")
    for name, px in (("4K", 3840), ("8K", 7680), ("16K", 15360)):
        say(f"  {name:>3}: {ppi / px / math.tan(math.radians(1 / 60)) * 0.0254:.1f} m")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("input")
    common.add_argument("-o", "--out", default="render16k_out", help="output folder")
    common.add_argument("--tv", default="4k,8k", type=lambda s: [x for x in s.lower().split(",") if x],
                        help="panel files to make: 4k, 8k or both (default both)")
    common.add_argument("--format", choices=("png", "tif", "jpg"), default="png", help="master format")
    i = sub.add_parser("image", parents=[common])
    i.add_argument("--ai", choices=("clean", "compressed", "off"), default="clean",
                   help="clean: renders and good photos; compressed: blocky JPEGs, WhatsApp images, noisy photos")
    i.add_argument("--fit", choices=("contain", "cover"), default="contain")
    i.add_argument("--background", default="black")
    i.set_defaults(run=cmd_image)
    g = sub.add_parser("page", parents=[common])
    g.add_argument("--width", type=int, default=1920, help="layout width in CSS px (default 1920)")
    g.add_argument("--wait", type=int, default=500, help="ms to settle after loading")
    g.set_defaults(run=cmd_page)
    c = sub.add_parser("check")
    c.add_argument("input")
    c.add_argument("--inches", type=float, default=100)
    c.set_defaults(run=cmd_check)
    a = p.parse_args()
    bad = set(getattr(a, "tv", [])) - set(PANELS)
    if bad:
        p.error(f"unknown --tv value: {', '.join(bad)}")
    a.run(a)


if __name__ == "__main__":
    main()
