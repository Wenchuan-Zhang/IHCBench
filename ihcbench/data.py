"""Load IHCBench questions from the Hugging Face dataset (or a local copy of it).

Every question is one row:

    id          question id (stable across releases)
    group       task group (see ihcbench/groups.py)
    part        Read, Score or Know
    step        step of a reading that the group tests (2-6), K for knowledge
    source      source dataset
    prompt      the full text sent to the model
    image       encoded image bytes, or None when the source does not allow redistribution
    image_file  relative path of the image; images that are not distributed are rebuilt to <image_root>/<image_file>
    answer      reference answer (JSON string)
    unit        sampling unit (patient, case, slide, ...), used for the bootstrap
    hard        True if the question belongs to IHCBench-Hard
"""
import glob
import json
import os

from .groups import BY_ID, GROUPS

HF_REPO = "WenchuanZhang/IHCBench"


def download(repo_id=HF_REPO, local_dir=None, groups=None, revision=None):
    """Download the dataset (or only some groups) with huggingface_hub and return the local folder."""
    from huggingface_hub import snapshot_download

    patterns = ["README.md", "LICENSE*"]
    for g in groups or [g.id for g in GROUPS]:
        patterns.append(f"data/{BY_ID[g].folder}/{g}-*.parquet")
    return snapshot_download(repo_id=repo_id, repo_type="dataset", local_dir=local_dir, allow_patterns=patterns, revision=revision)


def _parquet_files(root, group):
    return sorted(glob.glob(os.path.join(root, "data", BY_ID[group].folder, f"{group}-*.parquet")))


def load_group(root, group, hard_only=False, image_root=None, with_images=True):
    """Return the questions of one group as a list of dicts.

    root        folder of the downloaded dataset (from download())
    hard_only   keep only IHCBench-Hard questions
    image_root  folder of rebuilt images (ihcbench/rebuild); used when a row carries no image
    with_images False skips image bytes (for scoring, which needs only id and answer)
    """
    import pyarrow.parquet as pq

    files = _parquet_files(root, group)
    if not files:
        raise FileNotFoundError(f"no data files for group {group!r} under {root}")
    cols = ["id", "group", "part", "step", "source", "prompt", "image_file", "answer", "unit", "hard"] + (["image"] if with_images else [])
    rows = []
    for f in files:
        for r in pq.read_table(f, columns=cols).to_pylist():
            if hard_only and not r["hard"]:
                continue
            if with_images:
                img = r.pop("image")
                r["image_bytes"] = img["bytes"] if img else None
                if r["image_bytes"] is None and r["image_file"] and image_root:
                    p = os.path.join(image_root, r["image_file"])
                    if os.path.exists(p):
                        with open(p, "rb") as fh:
                            r["image_bytes"] = fh.read()
            rows.append(r)
    return rows


def available_groups(root):
    """Groups whose data files are present in root."""
    return [g.id for g in GROUPS if _parquet_files(root, g.id)]


def answers(rows):
    """Parse the JSON answers of a list of rows in place and return them."""
    for r in rows:
        if isinstance(r["answer"], str):
            r["answer"] = json.loads(r["answer"])
    return rows
