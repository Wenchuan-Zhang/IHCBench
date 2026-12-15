"""Command line: ihcbench download | run | score.

    ihcbench download --out data/IHCBench
    ihcbench run   --data data/IHCBench --model Qwen/Qwen3.5-9B --base-url http://localhost:8000/v1 --out preds/qwen.jsonl
    ihcbench score --data data/IHCBench --pred preds/qwen.jsonl [--hard]

Part scores are the plain mean of the headline measures of the accuracy-type groups of a part (one vote per group,
not weighted by the number of questions); the overall score is the mean of the three parts. The five groups scored by
mean absolute error are reported separately and do not enter these means, as in the paper.
"""
import argparse
import json
import os
import sys

from . import data as D
from .groups import BY_ID, GROUPS, PARTS


def _groups(args_groups, root):
    have = D.available_groups(root)
    want = args_groups.split(",") if args_groups else [g.id for g in GROUPS]
    for g in want:
        if g not in BY_ID:
            sys.exit(f"unknown group {g!r}")
    missing = [g for g in want if g not in have]
    if missing:
        print(f"note: no data files for {len(missing)} group(s): {', '.join(missing)}", file=sys.stderr)
    return [g for g in want if g in have]


def cmd_download(a):
    print(D.download(a.repo, a.out, a.groups.split(",") if a.groups else None))


def cmd_run(a):
    from . import run as R

    extra = json.loads(a.extra_body) if a.extra_body else None
    key = os.environ.get(a.api_key_env, "")
    for g in _groups(a.groups, a.data):
        rows = D.load_group(a.data, g, hard_only=a.hard, image_root=a.image_root)
        if a.limit:
            rows = rows[: a.limit]
        lacking = [r["id"] for r in rows if r["image_file"] and not r["image_bytes"]]
        if lacking:
            print(f"{g}: skipped, {len(lacking)} image(s) not available (rebuild them, see ihcbench/rebuild/README.md)")
            continue
        print(f"{g}: {len(rows)} questions")
        R.run(rows, a.out, a.model, a.base_url, key, concurrency=a.concurrency, max_tokens=a.max_tokens, max_side=a.max_side,
              extra_body=extra, timeout=a.timeout)


def cmd_score(a):
    from . import scoring as S
    from .run import load_outputs

    outputs = load_outputs(a.pred)
    res = {}
    for g in _groups(a.groups, a.data):
        rows = D.load_group(a.data, g, hard_only=a.hard, with_images=False)
        if not any(r["id"] in outputs for r in rows):
            continue
        res[g] = S.score_group(g, rows, outputs)
    lines = [f"{'group':32s} {'part':5s} {'n':>6s} {'answered':>8s} {'score':>8s}  measure"]
    for g, r in res.items():
        G = BY_ID[g]
        v = f"{r['value']:.2f}" if G.lower else f"{100 * r['value']:.1f}%"
        lines.append(f"{g:32s} {G.part:5s} {r['n']:6d} {r.get('n_answered', 0):8d} {v:>8s}  {G.metric}")
    means = {}
    for p in PARTS:
        acc = [res[g]["value"] for g in res if BY_ID[g].part == p and not BY_ID[g].lower]
        n_all = sum(1 for G in GROUPS if G.part == p and not G.lower)
        if acc:
            means[p] = (sum(acc) / len(acc), len(acc), n_all)
    lines.append("")
    for p, (m, k, n_all) in means.items():
        lines.append(f"IHCBench-{p}: {100 * m:.1f}% (mean of {k} of {n_all} accuracy-type groups)")
    if len(means) == 3 and all(k == n for _, k, n in means.values()):
        lines.append(f"Overall: {100 * sum(m for m, _, _ in means.values()) / 3:.1f}%")
    print("\n".join(lines))
    if a.json:
        with open(a.json, "w") as f:
            json.dump({"groups": res, "parts": {p: m for p, (m, _, _) in means.items()}}, f, indent=1)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ihcbench", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)

    p = sp.add_parser("download", help="download the dataset from Hugging Face")
    p.add_argument("--repo", default=D.HF_REPO)
    p.add_argument("--out", default="data/IHCBench")
    p.add_argument("--groups", default="", help="comma-separated group ids (default: all)")
    p.set_defaults(fn=cmd_download)

    p = sp.add_parser("run", help="answer the questions with a model behind an OpenAI-compatible endpoint")
    p.add_argument("--data", default="data/IHCBench")
    p.add_argument("--model", required=True)
    p.add_argument("--base-url", required=True, help="e.g. http://localhost:8000/v1 (vLLM) or a provider's endpoint")
    p.add_argument("--api-key-env", default="OPENAI_API_KEY", help="environment variable that holds the API key")
    p.add_argument("--out", required=True, help="JSONL file of answers (appended; reruns continue)")
    p.add_argument("--groups", default="")
    p.add_argument("--hard", action="store_true", help="only IHCBench-Hard")
    p.add_argument("--image-root", default="", help="folder of rebuilt images (ihcbench/rebuild)")
    p.add_argument("--max-tokens", type=int, default=4096)
    p.add_argument("--max-side", type=int, default=1024)
    p.add_argument("--extra-body", default="", help="JSON merged into each request, e.g. to switch reasoning off")
    p.add_argument("--concurrency", type=int, default=8)
    p.add_argument("--timeout", type=int, default=600)
    p.add_argument("--limit", type=int, default=0, help="first N questions per group (for a dry run)")
    p.set_defaults(fn=cmd_run)

    p = sp.add_parser("score", help="score a JSONL file of answers")
    p.add_argument("--data", default="data/IHCBench")
    p.add_argument("--pred", required=True)
    p.add_argument("--groups", default="")
    p.add_argument("--hard", action="store_true", help="score on IHCBench-Hard only")
    p.add_argument("--json", default="", help="also write the scores to this JSON file")
    p.set_defaults(fn=cmd_score)

    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
