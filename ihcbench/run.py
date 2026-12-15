"""Ask a generative VLM the IHCBench questions through an OpenAI-compatible chat-completions endpoint.

The defaults are the settings of the paper: one user message with the image (if any) followed by the prompt, the image
downscaled to at most 1,024 pixels on the longer side (Lanczos) and sent as JPEG at quality 95, greedy decoding
(temperature 0, seed 0) and at most 4,096 answer tokens. Generative VLMs with a reasoning switch were evaluated with
reasoning off; pass the switch with --extra-body, e.g. '{"chat_template_kwargs": {"enable_thinking": false}}' for vLLM.

Answers are appended to a JSONL file (one line per question: id, group, output, finish_reason, token counts); a run that
is interrupted continues where it stopped.
"""
import base64
import concurrent.futures as cf
import io
import json
import os
import threading
import time
import urllib.request

from PIL import Image

DEFAULTS = dict(max_side=1024, jpeg_quality=95, temperature=0, seed=0, max_tokens=4096)


def encode_image(data, max_side=DEFAULTS["max_side"], quality=DEFAULTS["jpeg_quality"]):
    im = Image.open(io.BytesIO(data)).convert("RGB")
    if max(im.size) > max_side:
        s = max_side / max(im.size)
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality)
    return base64.b64encode(buf.getvalue()).decode()


def build_messages(row, max_side=DEFAULTS["max_side"]):
    if row.get("image_file"):
        if not row.get("image_bytes"):
            raise FileNotFoundError(f"image of {row['id']} is not in the dataset; rebuild it (ihcbench/rebuild) and pass --image-root")
        content = [{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + encode_image(row["image_bytes"], max_side)}},
                   {"type": "text", "text": row["prompt"]}]
    else:
        content = row["prompt"]
    return [{"role": "user", "content": content}]


def _post(url, body, key, timeout):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())


def ask(row, model, base_url, key="", max_tokens=DEFAULTS["max_tokens"], max_side=DEFAULTS["max_side"], extra_body=None,
        timeout=600, retries=3):
    body = dict(model=model, messages=build_messages(row, max_side), temperature=DEFAULTS["temperature"], seed=DEFAULTS["seed"],
                max_tokens=max_tokens, **(extra_body or {}))
    rec = dict(id=row["id"], group=row["group"])
    t0 = time.time()
    for attempt in range(retries):
        try:
            d = _post(base_url.rstrip("/") + "/chat/completions", body, key, timeout)
            ch = d["choices"][0]
            usage = d.get("usage") or {}
            rec.update(output=ch["message"].get("content") or "", finish_reason=ch.get("finish_reason"),
                       prompt_tokens=usage.get("prompt_tokens"), completion_tokens=usage.get("completion_tokens"))
            rec.pop("error", None)
            break
        except Exception as e:  # noqa: BLE001 - network errors are retried and recorded
            rec["error"] = f"{type(e).__name__}: {e}"[:500]
            time.sleep(2 * (attempt + 1))
    rec["seconds"] = round(time.time() - t0, 2)
    return rec


def done_ids(path):
    out = set()
    if os.path.exists(path):
        with open(path) as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    if not r.get("error"):
                        out.add(r["id"])
    return out


def run(rows, out_path, model, base_url, key="", concurrency=8, **kw):
    """Answer every row not yet answered in out_path. Returns (n_answered_now, n_errors)."""
    todo = [r for r in rows if r["id"] not in done_ids(out_path)]
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    lock = threading.Lock()
    n_ok = n_err = 0
    with open(out_path, "a") as f, cf.ThreadPoolExecutor(concurrency) as ex:
        futs = [ex.submit(ask, r, model, base_url, key, **kw) for r in todo]
        for i, fu in enumerate(cf.as_completed(futs), 1):
            rec = fu.result()
            with lock:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
            if rec.get("error"):
                n_err += 1
            else:
                n_ok += 1
            if i % 200 == 0 or i == len(futs):
                print(f"  {i}/{len(futs)} answered, {n_err} errors", flush=True)
    return n_ok, n_err


def load_outputs(path):
    """id -> output text; when an id occurs more than once the last answer without an error wins."""
    out = {}
    with open(path) as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                if not r.get("error"):
                    out[r["id"]] = r.get("output") or ""
    return out
