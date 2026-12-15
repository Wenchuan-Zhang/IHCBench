"""Rebuild the IHCBench question images that are not redistributed (IGNITE, Patherea, BCData).

IHCBench does not ship the images it derived from these three datasets, so each user redraws them from their own
copy of the original public downloads. The recipes in ``recipes/<dataset>.jsonl.gz`` say, for every image, which
original file to read, how to crop it, how to resize it, where to draw circles, letters or a montage, and how to save
it. ``checksums.tsv`` holds the SHA-256 of every image file the benchmark used and of its decoded RGB pixels.

    python -m ihcbench.rebuild.rebuild_images --ignite <dir or images.zip> --patherea <dir> --bcdata <dir or BCData.zip> --out <dir>
    python -m ihcbench.rebuild.rebuild_images --check --out <dir>

Any subset of the three sources can be given; only the images that need those sources are written. Each image is
written to ``<out>/<image_file>`` (the ``image_file`` field of the benchmark records). See README.md in this folder.

Requires Pillow only. The drawing code is adapted step for step from the scripts that built the benchmark; with
Pillow from PyPI the output is identical to the benchmark's images, byte for byte (README.md lists the builds checked).
"""
import argparse
import collections
import gzip
import hashlib
import io
import json
import math
import os
import re
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
RECIPES = os.path.join(HERE, "recipes")
FONTS = os.path.join(HERE, "fonts")
CHECKSUMS = os.path.join(HERE, "checksums.tsv")
DATASETS = ("ignite", "patherea", "bcdata")
RESAMPLE = {"bicubic": Image.BICUBIC}

# Patherea file names carry slide identifiers of the originating institution, so the benchmark never uses them.
# A tile is named "<subset key>_<first 12 hex digits of sha256('IHCBMK-pilot|patherea|<subset>|<file name>')>",
# where <subset> is taken from the folder name Patherea_<subset>_224_v<version>. Only these three subsets are used.
PATHEREA_SUBSETS = {"Breast_P1": "breast", "GNET": "gnet", "LNET": "lnet"}
PATHEREA_DIR = re.compile(r"^Patherea_(.+)_224_v[\d.]+$")


def patherea_key(subset, file_name):
    salt = f"IHCBMK-pilot|patherea|{subset}|{file_name}"
    return f"{PATHEREA_SUBSETS[subset]}_{hashlib.sha256(salt.encode()).hexdigest()[:12]}"


# ---------------------------------------------------------------- finding the original files
def _skip(parts):
    return any(p == "__MACOSX" for p in parts) or parts[-1].startswith("._")


def _entries(root):
    """Every file under root (a folder, or a single zip file), with the zip archives under root opened too.
    Yields (path parts, location); a location is ("file", path) or ("zip", zip path, member name)."""
    if os.path.isfile(root):
        roots = [root]
        walk = []
    else:
        roots = []
        walk = os.walk(root, followlinks=True)
    for dp, dns, fns in walk:
        dns[:] = sorted(d for d in dns if d != "__MACOSX")
        for fn in sorted(fns):
            p = os.path.join(dp, fn)
            if fn.lower().endswith(".zip"):
                roots.append(p)
            else:
                parts = os.path.relpath(p, root).replace(os.sep, "/").split("/")
                if not _skip(parts):
                    yield parts, ("file", p)
    for z in roots:
        if not zipfile.is_zipfile(z):
            continue
        with zipfile.ZipFile(z) as zf:
            for m in zf.namelist():
                if m.endswith("/"):
                    continue
                parts = m.split("/")
                if not _skip(parts):
                    yield parts, ("zip", z, m)


def index_source(dataset, root):
    """Map the names the recipes use to locations in the user's download.
    ignite:   'pdl1/pdl1/<region>.png' (last three parts of images/pdl1/pdl1/<region>.png in images.zip)
    bcdata:   'images/test/<n>.png'    (last three parts of BCData/images/test/<n>.png in BCData.zip)
    patherea: '<subset key>_<hash>'    (from Patherea_<subset>_224_v<version>/images/<file name>.png)"""
    idx = {}
    for parts, loc in _entries(root):
        if not parts[-1].lower().endswith(".png"):
            continue
        if dataset == "patherea":
            if len(parts) < 3 or parts[-2] != "images":
                continue
            m = PATHEREA_DIR.match(parts[-3])
            if not m or m.group(1) not in PATHEREA_SUBSETS:
                continue
            key = patherea_key(m.group(1), parts[-1])
        elif dataset == "ignite":
            if len(parts) < 3 or parts[-3:-1] != ["pdl1", "pdl1"]:
                continue
            key = "/".join(parts[-3:])
        else:
            if len(parts) < 3 or parts[-3:-1] != ["images", "test"]:
                continue
            key = "/".join(parts[-3:])
        idx.setdefault(key, loc)
    return idx


def source_key(src):
    if src["dataset"] == "patherea":
        return src["key"]
    return "/".join(src["member"].split("/")[-3:])


# ---------------------------------------------------------------- reading and drawing (worker side)
_ZIPS = {}
_CACHE = collections.OrderedDict()
_CACHE_N = 3


def read_bytes(loc):
    if loc[0] == "file":
        with open(loc[1], "rb") as f:
            return f.read()
    z = _ZIPS.get(loc[1])
    if z is None:
        z = _ZIPS[loc[1]] = zipfile.ZipFile(loc[1])
    return z.read(loc[2])


def decoded(loc, alpha):
    """The whole original image as RGB. alpha='white': an RGBA image is laid on a white background first (IGNITE);
    alpha='drop': plain conversion to RGB (Patherea, BCData). Large IGNITE regions are kept in a small cache."""
    key = (loc, alpha)
    if key in _CACHE:
        _CACHE.move_to_end(key)
        return _CACHE[key]
    im = Image.open(io.BytesIO(read_bytes(loc)))
    if alpha == "white" and im.mode == "RGBA":
        bg = Image.new("RGB", im.size, "white")
        bg.paste(im, mask=im.getchannel("A"))
        im = bg
    im = im.convert("RGB")
    _CACHE[key] = im
    while len(_CACHE) > _CACHE_N:
        _CACHE.popitem(last=False)
    return im


def load(src, loc):
    im = decoded(loc, src["alpha"])
    if "box" in src:
        im = im.crop(tuple(src["box"]))
    return im


_FONTS = {}


def font(name, size):
    if (name, size) not in _FONTS:
        _FONTS[name, size] = ImageFont.truetype(os.path.join(FONTS, name), size)
    return _FONTS[name, size]


def placed(f, letter, xy, anchor, widths, mask_offset):
    """Where to call ImageDraw.text so that the letter lands on the same pixels as when the benchmark was built.

    The images were drawn with Pillow's Raqm layout engine. The basic layout engine (Pillow builds without Raqm, such
    as conda-forge's, or Windows without FriBiDi) renders the same glyph mask but places some letters one pixel to
    the side. mask_offset holds the mask offsets Raqm gave, one per stroke width drawn (outline, then fill); if this
    Pillow gives other offsets, xy is shifted by the whole-pixel difference, which leaves the sub-pixel start, and so
    the glyph mask, unchanged."""
    x, y = xy
    start = (math.modf(x)[0], math.modf(y)[0])
    try:
        got = [f.getmask2(letter, "L", stroke_width=w, anchor=anchor, start=start)[1] for w in widths]
    except TypeError:                                        # Pillow older than 9.2: no sub-pixel start
        return x, y
    shifts = {(r[0] - g[0], r[1] - g[1]) for r, g in zip(mask_offset, got)}
    if len(shifts) != 1:
        return x, y
    dx, dy = shifts.pop()
    return x + dx, y + dy


def draw(r, locs):
    """The rebuilt image before saving (kinds crop, cells, montage). locs: one location per source, in recipe order."""
    kind = r["kind"]
    if kind == "crop":
        im = load(r["source"], locs[0])
    elif kind == "cells":                                    # eval/build_cellset.py render()
        im = load(r["source"], locs[0]).resize(tuple(r["resize"]), RESAMPLE[r["resample"]])
        d = ImageDraw.Draw(im)
        c = r["circles"]
        for box in c["boxes"]:
            d.ellipse(box, outline=tuple(c["outline"]), width=c["width"])
        t = r["letters"]
        f = font(t["font"], t["size"])
        for it in t["items"]:
            xy = placed(f, it["letter"], it["xy"], t["anchor"], (t["stroke_width"], 0), it["mask_offset"])
            d.text(xy, it["letter"], font=f, fill=tuple(t["fill"]), anchor=t["anchor"], stroke_width=t["stroke_width"],
                   stroke_fill=tuple(t["stroke_fill"]))
    elif kind == "montage":                                  # eval/build_rank.py montage(); ImageOps.pad spelt out
        im = Image.new("RGB", tuple(r["canvas"]), tuple(r["background"]))
        for p, loc in zip(r["panels"], locs):
            im.paste(load(p["source"], loc).resize(tuple(p["resize"]), RESAMPLE[r["resample"]]), tuple(p["at"]))
        d = ImageDraw.Draw(im)
        t = r["tags"]
        f = font(t["font"], t["size"])
        for tag in t["items"]:
            d.rectangle(tag["box"], fill=tuple(t["fill"]), outline=tuple(t["outline"]), width=t["width"])
            xy = placed(f, tag["letter"], tag["xy"], t["anchor"], (0,), tag["mask_offset"])
            d.text(xy, tag["letter"], font=f, fill=tuple(t["text_fill"]), anchor=t["anchor"])
    else:
        raise ValueError(f"unknown recipe kind {kind!r}")
    return im


def render(r, locs):
    """Return the bytes of the rebuilt image."""
    if r["kind"] == "copy":                                  # the benchmark used the original file as it is
        return read_bytes(locs[0])
    im = draw(r, locs)
    buf = io.BytesIO()
    s = r["save"]
    if s["format"] == "JPEG":
        im.save(buf, "JPEG", quality=s["quality"])
    else:
        im.save(buf, s["format"])
    return buf.getvalue()


def matches(path, want):
    """True if the file is byte for byte the benchmark's file, or decodes to the same RGB pixels.
    want: (width, height, sha256 of the RGB pixels, sha256 of the file)."""
    with open(path, "rb") as f:
        if hashlib.sha256(f.read()).hexdigest() == want[3]:
            return True
    with Image.open(path) as im:
        rgb = im.convert("RGB")
        return list(rgb.size) == [want[0], want[1]] and hashlib.sha256(rgb.tobytes()).hexdigest() == want[2]


def work(job):
    """One batch of recipes (batched by their first source file, so a large IGNITE region is decoded once)."""
    out_dir, items, verify = job
    res = []
    for r, locs, want in items:
        dst = os.path.join(out_dir, r["image_file"])
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        tmp = dst + ".part"
        with open(tmp, "wb") as f:
            f.write(render(r, locs))
        os.replace(tmp, dst)
        ok = None
        if verify and want is not None:
            ok = matches(dst, want)
        res.append((r["group"], r["image_file"], ok))
    return res


# ---------------------------------------------------------------- driver
def read_recipes(dataset):
    with gzip.open(os.path.join(RECIPES, f"{dataset}.jsonl.gz"), "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def read_checksums():
    out = {}
    with open(CHECKSUMS, encoding="utf-8") as f:
        head = f.readline().rstrip("\n").split("\t")
        for line in f:
            row = dict(zip(head, line.rstrip("\n").split("\t")))
            out[row["image_file"]] = (int(row["width"]), int(row["height"]), row["sha256_rgb"], row["sha256_file"])
    return out


HINT = {
    "ignite": lambda keys: "they are in images.zip of Zenodo record 17735903",
    "bcdata": lambda keys: "they are in BCData.zip",
    "patherea": lambda keys: "they are in " + ", ".join(
        f"Patherea_{s}_224_v1.1.zip" for s, k in PATHEREA_SUBSETS.items() if any(x.startswith(k + "_") for x in keys)),
}


def sources_of(r):
    return [p["source"] for p in r["panels"]] if r["kind"] == "montage" else [r["source"]]


def check(out_dir, only):
    """Compare an existing output folder with checksums.tsv."""
    want = read_checksums()
    groups = {}
    with open(CHECKSUMS, encoding="utf-8") as f:
        head = f.readline().rstrip("\n").split("\t")
        for line in f:
            row = dict(zip(head, line.rstrip("\n").split("\t")))
            groups[row["image_file"]] = row["group"]
    n, present, good, bad = collections.Counter(), collections.Counter(), collections.Counter(), []
    for fn, g in sorted(groups.items()):
        if only and g not in only:
            continue
        n[g] += 1
        p = os.path.join(out_dir, fn)
        if os.path.exists(p):
            present[g] += 1
            if matches(p, want[fn]):
                good[g] += 1
            else:
                bad.append(fn)
    print(f"{'group':24s} {'expected':>8s} {'present':>8s} {'verified':>9s}")
    for g in sorted(n):
        print(f"{g:24s} {n[g]:8d} {present[g]:8d} {good[g]:9d}")
    print(f"{'total':24s} {sum(n.values()):8d} {sum(present.values()):8d} {sum(good.values()):9d}")
    if bad:
        print(f"\n{len(bad)} images differ from checksums.tsv, e.g. {bad[:5]}")
    return 0 if sum(good.values()) == sum(n.values()) else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--ignite", help="folder holding the IGNITE download (images.zip, or its unpacked images/ folder), or images.zip itself")
    ap.add_argument("--patherea", help="folder holding the Patherea downloads (Patherea_<subset>_224_v1.1.zip files and/or their unpacked folders)")
    ap.add_argument("--bcdata", help="folder holding BCData.zip or its unpacked BCData/ folder, or BCData.zip itself")
    ap.add_argument("--out", required=True, help="output folder; each image goes to <out>/<image_file>")
    ap.add_argument("--groups", default="", help="comma-separated benchmark groups to rebuild (default: all that the given sources allow)")
    ap.add_argument("--workers", type=int, default=1, help="parallel processes (default 1)")
    ap.add_argument("--no-verify", action="store_true", help="do not compare the written images with checksums.tsv")
    ap.add_argument("--check", action="store_true", help="only compare an existing --out folder with checksums.tsv; no sources needed")
    args = ap.parse_args(argv)
    only = {g for g in args.groups.split(",") if g}
    if args.check:
        return check(args.out, only)

    roots = {d: getattr(args, d) for d in DATASETS if getattr(args, d)}
    if not roots:
        ap.error("give at least one of --ignite, --patherea, --bcdata (or --check)")
    for d, p in roots.items():
        if not os.path.exists(p):
            ap.error(f"--{d}: {p} does not exist")
    want = {} if args.no_verify else read_checksums()

    todo, missing, n_recipes = [], collections.defaultdict(set), collections.Counter()
    for d, root in roots.items():
        recipes = [r for r in read_recipes(d) if not only or r["group"] in only]
        if not recipes:
            continue
        print(f"[{d}] indexing {root} ...", flush=True)
        idx = index_source(d, root)
        print(f"[{d}] {len(idx)} candidate files found", flush=True)
        for r in recipes:
            n_recipes[r["group"]] += 1
            keys = [source_key(s) for s in sources_of(r)]
            lost = [k for k in keys if k not in idx]
            if lost:
                missing[d].update(lost)
                continue
            todo.append((r, [idx[k] for k in keys], want.get(r["image_file"])))
    if only - set(n_recipes):
        print("note: no recipe for these groups with the sources given: " + ", ".join(sorted(only - set(n_recipes))))

    batches = collections.defaultdict(list)                 # batch by first source file
    for t in todo:
        batches[t[1][0]].append(t)
    jobs = [(args.out, items, not args.no_verify) for _, items in sorted(batches.items(), key=lambda kv: str(kv[0]))]
    results = []
    if args.workers > 1 and len(jobs) > 1:
        with ProcessPoolExecutor(args.workers) as ex:
            for res in ex.map(work, jobs, chunksize=1):
                results += res
    else:
        for i, job in enumerate(jobs, 1):
            results += work(job)
            if i % 50 == 0:
                print(f"  {i}/{len(jobs)} source files done", flush=True)

    written = collections.Counter(g for g, _, _ in results)
    good = collections.Counter(g for g, _, ok in results if ok)
    bad = sorted(f for _, f, ok in results if ok is False)
    unchecked = sorted(f for _, f, ok in results if ok is None and not args.no_verify)
    print(f"\n{'group':24s} {'recipes':>8s} {'written':>8s}" + ("" if args.no_verify else f" {'verified':>9s}"))
    for g in sorted(n_recipes):
        print(f"{g:24s} {n_recipes[g]:8d} {written[g]:8d}" + ("" if args.no_verify else f" {good[g]:9d}"))
    print(f"{'total':24s} {sum(n_recipes.values()):8d} {sum(written.values()):8d}" + ("" if args.no_verify else f" {sum(good.values()):9d}"))
    rc = 0
    path = os.path.join(args.out, "rebuild_missing.txt")
    if missing:
        rc = 1
        os.makedirs(args.out, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            for d in sorted(missing):
                for k in sorted(missing[d]):
                    f.write(f"{d}\t{k}\n")
        print("\nsource files not found (Patherea tiles are listed by their benchmark key, not by file name):")
        for d in sorted(missing):
            print(f"  {d}: {len(missing[d])} files, e.g. {sorted(missing[d])[:3]}; {HINT[d](missing[d])}")
        print(f"  full list: {path}")
    elif os.path.exists(path):
        os.remove(path)
    if bad:
        rc = 1
        print(f"\n{len(bad)} images differ from checksums.tsv, e.g. {bad[:5]}")
        print("  (a Pillow build with another JPEG library, such as IJG libjpeg in the Anaconda defaults channel, changes the"
              " JPEG images slightly; see README.md)")
    if unchecked:
        print(f"\n{len(unchecked)} images have no checksum, e.g. {unchecked[:3]}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
