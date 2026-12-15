# Rebuilding the images that IHCBench does not redistribute

Eleven IHCBench groups (3,671 questions) use images derived from three public datasets, **IGNITE**, **Patherea** and
**BCData**, and IHCBench does not redistribute those images. The questions, answers and image file names are
released; the images are redrawn on your machine from your own copy of the original downloads by `rebuild_images.py`.
The rebuilt images are identical to the images the benchmark was run on (see [Verification](#verification)).

| group | questions | dataset | image |
|---|---:|---|---|
| `pdl1_tps_ignite` | 349 | IGNITE | a field cropped from a PD-L1 region (PNG) |
| `count_ignite` | 349 | IGNITE | the same fields as `pdl1_tps_ignite` (PNG) |
| `assess_pdl1_ignite` | 200 | IGNITE | a field crop (PNG) |
| `declining_ignite` | 323 | IGNITE | a field crop (PNG) |
| `tumourcell_ignite` | 377 | IGNITE | a field crop enlarged 2.5 times, four cells circled and lettered A to D (JPEG) |
| `rank4_tps_ignite` | 25 | IGNITE | 2 x 2 montage of four fields lettered A to D (JPEG) |
| `count_patherea` | 1,351 | Patherea | an original 224-pixel tile, unchanged (PNG) |
| `assess_ki67_patherea` | 309 | Patherea | an original tile, unchanged (PNG) |
| `tumourcell_patherea` | 314 | Patherea | a tile enlarged 4 times, four cells circled and lettered A to D (JPEG) |
| `rank6_ki67_patherea` | 30 | Patherea | 2 x 3 montage of six tiles lettered A to F (JPEG) |
| `rank6_ki67_bcdata` | 44 | BCData | 2 x 3 montage of six test images lettered A to F (JPEG) |

## 1. Download the original data

Only the files below are needed (7,378,960,854 bytes, about 7.4 GB, in all). Read each dataset's terms of use on its
page before downloading.

| dataset | where | files | bytes | checksum |
|---|---|---|---:|---|
| IGNITE | Zenodo record 17735903, <https://zenodo.org/records/17735903> | `images.zip` | 5,741,542,470 | MD5 `1a8bf1f245d1c7c7405f8f869b04cacc` |
| Patherea (v1.1) | Hugging Face dataset `ds2268/patherea`, <https://huggingface.co/datasets/ds2268/patherea> (we used commit `eb8a6c38`) | `Patherea_Breast_P1_224_v1.1.zip` | 134,068,022 | SHA-256 `1194dbfb145ca3aee1a27fcff9d92799d73d34b5da972118424a7b67047034e7` |
| | | `Patherea_GNET_224_v1.1.zip` | 266,893,602 | SHA-256 `b8c09f53f01300dd14bba105e9938367b3905e2a20b0de4530ac6f4f65adc2bd` |
| | | `Patherea_LNET_224_v1.1.zip` | 382,577,512 | SHA-256 `41f5f5526a3cea1a29dca6a29a73e586293b92c6ce2e9b88348c03dd07aa37ea` |
| BCData | <https://sites.google.com/view/bcdataset> (links a Google Drive file) | `BCData.zip` | 853,879,248 | SHA-256 `56a32fd4310064c335c3863bfc9bbe5149a03880e4bedb4fe12da124287d770d` |

The other files of these datasets (IGNITE annotations, the second Patherea breast reader `Patherea_Breast_P2_224_v1.1.zip`,
BCData annotations) are not needed for the images.

Put them in one folder per dataset. The zip files do not need to be unpacked; unpacked folders work too:

```
downloads/
├── ignite/
│   └── images.zip                          # or the unpacked images/pdl1/pdl1/*.png
├── patherea/
│   ├── Patherea_Breast_P1_224_v1.1.zip     # or the unpacked Patherea_Breast_P1_224_v1.1/images/*.png
│   ├── Patherea_GNET_224_v1.1.zip
│   └── Patherea_LNET_224_v1.1.zip
└── bcdata/
    └── BCData.zip                          # or the unpacked BCData/images/test/*.png
```

The script searches the whole folder you name (and every zip file in it), so extra files and extra folder levels do
not matter. What it looks for is the end of each path: `pdl1/pdl1/<region>.png` for IGNITE,
`Patherea_<subset>_224_v<version>/images/<tile>.png` for Patherea, and `images/test/<n>.png` for BCData. The
`__MACOSX` folders and `._*` files inside the Patherea zips are ignored.

## 2. Rebuild

Requires Python 3.9 or later and Pillow from PyPI (tested with Pillow 10.2 to 13.0, see below); nothing else.

```
python -m ihcbench.rebuild.rebuild_images \
    --ignite downloads/ignite --patherea downloads/patherea --bcdata downloads/bcdata \
    --out ihcbench_images --workers 8
```

Each image is written to `<out>/<image_file>`, where `image_file` is the field of that name in the question records
(for example `ihcbench_images/pdl1_tps_ignite/patient1_pdl1_roi3.png`). Any subset of the three sources may be given;
only the images those sources allow are written, and `--groups count_ignite,pdl1_tps_ignite` limits the run to some
groups. The script prints, per group, how many recipes there are, how many images were written and how many match
their checksum. Source files that were not found are listed in `<out>/rebuild_missing.txt` (Patherea tiles by their
benchmark key, see below). The exit status is 0 only if nothing was missing and every image matched. On our machine
the run took about two minutes with one worker and under 20 seconds with eight; each worker needs up to about
0.4 GB of memory, and the output takes 0.62 GB.

## Verification

Unless `--no-verify` is given, every written image is compared with `checksums.tsv`, which was made from the images
the benchmark was run on. An image counts as verified if the file is byte for byte the same, or if it decodes to the
same RGB pixels. `--check --out <dir>` repeats the comparison on an existing folder without the source data.

| column | meaning |
|---|---|
| `image_file` | path below the output folder |
| `group`, `dataset` | benchmark group and source dataset |
| `format` | `PNG` or `JPEG` |
| `width`, `height` | size in pixels |
| `sha256_rgb` | SHA-256 of the decoded pixels: `hashlib.sha256(PIL.Image.open(f).convert("RGB").tobytes())` (rows top to bottom, 3 bytes per pixel, no header) |
| `sha256_file` | SHA-256 of the file as the benchmark used it |

To check a folder without this package:

```python
import csv, hashlib, os
from PIL import Image
for r in csv.DictReader(open("checksums.tsv"), delimiter="\t"):
    with Image.open(os.path.join("ihcbench_images", r["image_file"])) as im:
        assert hashlib.sha256(im.convert("RGB").tobytes()).hexdigest() == r["sha256_rgb"], r["image_file"]
```

### Pillow builds

Use Pillow from PyPI (`pip install pillow`). The PNG images are lossless crops or unchanged originals and do not
depend on the Pillow build. The JPEG images (circled cells and montages, 790 files) depend on Pillow's bicubic resize
and ellipse drawing, on FreeType and the text layout for the letters, and on the JPEG library, which both writes the
file and decodes it when the pixels are compared. We rebuilt all 3,671 images from the original downloads with these
builds on Linux (x86-64) and compared them with the benchmark's images:

| Pillow | from | Python | JPEG library | FreeType | text layout | result |
|---|---|---|---|---|---|---|
| 10.2.0, 10.3.0, 10.4.0, 11.0.0, 11.1.0, 11.2.1, 11.3.0, 12.0.0, 12.3.0, 13.0.0 | PyPI wheels | 3.8 to 3.11 | libjpeg-turbo 3.0.1 to 3.2.0 | 2.13.2 to 2.14.3 | Raqm | all 3,671 identical, files byte for byte |
| the same ten | PyPI wheels | 3.8 to 3.11 | as above | as above | basic (forced) | all 3,671 identical |
| 11.3.0 | conda-forge | 3.14 | libjpeg-turbo 3.1 | 2.14.1 | basic | all 3,671 identical, files byte for byte |
| 11.0.0 | Anaconda `defaults` channel | 3.11 | IJG libjpeg 9e | 2.14.1 | basic | the 2,881 PNG images identical; the 790 JPEG images differ slightly (below) |

IJG libjpeg 9 encodes and decodes JPEG differently from libjpeg-turbo, so with such a build the JPEG images cannot
match, and even the benchmark's own JPEG files decode to slightly different pixels. On our 790 JPEG images, an image
written by IJG libjpeg 9e and the benchmark's file, both decoded with libjpeg-turbo, differ by 0.32 grey levels on
average (PSNR 46.7 dB at worst, 48.5 dB median); at most 0.6% of an image's pixels differ by more than 8 levels,
96% of those within 8 pixels of a drawn circle, letter or panel edge, and the largest difference is 44 levels.
Decoding the benchmark's own files with IJG libjpeg instead of libjpeg-turbo changes them by a similar amount (0.41
on average, PSNR 42.2 dB at worst). Differences of this size cannot be seen and move no cell, circle or letter; we
expect little effect on a model's answers but have not measured it. If `--check` reports JPEG differences, install
Pillow from PyPI in a fresh environment and run the script again.

## How Patherea tiles are found

The original Patherea file names contain identifiers of the originating institution's slides, so IHCBench never
uses or ships them. Each tile is known instead by `<key>_<hash>`: `<key>` is `breast`, `gnet` or `lnet` for the
subsets `Breast_P1`, `GNET` and `LNET`, and `<hash>` is the first 12 hexadecimal digits of the SHA-256 of the text
`IHCBMK-pilot|patherea|<subset>|<file name>` (for example `breast_0081dd287daa`). The script computes this name for
every tile in your download and matches it with the recipes, so the original names never appear in the benchmark
files or in the script's output.

## The recipes

`recipes/ignite.jsonl.gz`, `recipes/patherea.jsonl.gz` and `recipes/bcdata.jsonl.gz` hold one JSON object per image.
All coordinates are pixels, boxes are `[left, top, right, bottom]` as in Pillow.

| field | meaning |
|---|---|
| `image_file`, `group` | where the image goes, and its benchmark group |
| `kind` | `copy` (the original file, byte for byte), `crop`, `cells` or `montage` |
| `source` | `dataset`; `member` (path inside the original zip) or, for Patherea, `key`; `box` (crop, IGNITE only); `alpha`: `white` lays an RGBA image on a white background before converting to RGB (IGNITE regions are RGBA), `drop` converts to RGB directly |
| `resize`, `resample` | output size of the resized crop or panel; always bicubic |
| `circles` | `cells` only: ellipse boxes in output pixels, outline colour and width |
| `letters` | `cells` only: each letter, its position `xy` (centre of the letter, anchor `mm`) and `mask_offset` (below); font, size, colour, and the black outline (`stroke_width` 3) |
| `canvas`, `background`, `panels`, `tags` | `montage` only: canvas size and colour; each panel's source, size and top-left position; the white letter boxes in the panels' top-left corners, and their letters with `xy` and `mask_offset` |
| `save` | `PNG`, or `JPEG` with `quality` 95 (Pillow's other defaults) |

The letter positions and circle boxes were computed when the benchmark was built (the letter goes in the first of
eight directions around its circle that stays inside the image and clear of the other circles and letters); the
recipes store the results, so the script only draws. The images were drawn with Pillow's Raqm text layout. Without
Raqm, Pillow uses its basic layout (conda-forge's Pillow has no Raqm, and the PyPI wheels fall back to the basic
layout when the system has no FriBiDi library); it renders the same glyphs but places some letters one pixel to the
side. `mask_offset` stores the glyph-mask offsets Raqm
gave (`ImageFont.getmask2`, one per stroke width: outline, then fill); when the installed Pillow gives other offsets,
the script moves the letter by the whole-pixel difference, which makes the result identical with either layout.

## Licences

- **The rebuilt images remain under the licence of the dataset they come from**: IGNITE, CC BY-NC-SA 4.0; Patherea,
  CC BY-NC 4.0; BCData, non-commercial research use only (its terms do not grant redistribution). Use them for
  non-commercial research, cite the datasets, and do not pass the rebuilt images on except as these licences allow
  (for BCData, not at all).
- The recipes hold no image content: crop boxes, panel layouts, IGNITE and BCData file names, hashed Patherea names,
  and the positions of the circled cells, which come from the datasets' cell annotations (the same coordinates are
  given in the answers of the `tumourcell_*` questions).
- `fonts/DejaVuSans-Bold.ttf` (DejaVu fonts 2.37) is used to draw the letters. It is distributed under the Bitstream
  Vera and Arev font licences, reproduced in `fonts/LICENSE_DejaVu.txt`.

Datasets:

- IGNITE: *A tissue and cell-level annotated H&E and PD-L1 histopathology image dataset in non-small cell lung
  cancer*, arXiv:2507.16855; data: Zenodo record 17735903.
- Patherea: *Patherea: Cell Detection and Classification for the 2020s*, arXiv:2412.16425; data: Hugging Face
  `ds2268/patherea`.
- BCData: *BCData: A Large-Scale Dataset and Benchmark for Cell Detection and Counting*, MICCAI 2020,
  doi:10.1007/978-3-030-59722-1_28.
