"""Answer extraction and label normalisation for IHCBench.

Every IHCBench question asks for one JSON object as the reply. The functions here pull that object out of a free-text model
output and map its values onto the labels used in the reference answers. They are a line-by-line port of the parser that
scored the results in the paper; changing them changes the scores.

How untidy replies are read (all groups):
  * Only the text after the last ``</think>`` is read, so a reasoning trace closed by ``</think>`` is ignored.
  * Markdown-escaped underscores (``\\_``) are read as ``_``, so ``positive\\_percent`` is the key ``positive_percent``.
  * Every top-level ``{...}`` span (braces matched by depth) is tried, from the last one backwards. A span is accepted when it
    parses as JSON as it stands, or after all single quotes are replaced by double quotes, and is an object containing at least
    one of the expected keys. Code fences, prose before or after the object, and earlier drafts of the answer therefore do not
    matter: the last valid object wins.
  * When no span is accepted (for example truncated or malformed JSON), each expected key is looked up with a lenient regular
    expression (``"key": value``, ``'key' = value``, ``key: value``); the last match wins and its value is the raw text up to the
    next quote, comma, closing brace or line break.
  * A value that cannot be mapped onto a valid label is "unparseable"; ``ihcbench.scoring`` scores it as a wrong answer (or, for
    the mean-absolute-error groups, leaves it out of the mean).

Two guards were added that the original code did not have; neither changes any published number, because in both cases the
original raised an exception instead of returning a score:
  * ``norm_ki67`` returns ``None`` for an integer too large to convert to a float.
  * ``ihcbench.scoring`` reads a "not assessable" HER2 reply (``norm_her2`` returns ``NA``) as unparseable.
"""
import json
import re

# Canonical label sets (index order matters where the original code compared indices).
LOC = ["none", "nuclear", "cytoplasmic/membranous", "both"]
INT = ["negative", "weak", "moderate", "strong"]               # ordinal
HER2 = ["0", "1+", "2+", "3+"]                                  # ordinal
NA = "not assessable"
ASSESS = ["positive", "negative", "no tumor cells", "not assessable"]
MIHC_CELLS = ["none", "lymphocytes", "epithelial cells", "both"]


# ---------------------------------------------------------------- JSON extraction

def _objects(text):
    """All top-level ``{...}`` spans of ``text``, found by matching braces by depth."""
    out, depth, start = [], 0, None
    for i, ch in enumerate(text):
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth:
            depth -= 1
            if depth == 0:
                out.append(text[start:i + 1])
    return out


def extract(text, keys):
    """Return the last JSON object in ``text`` that contains any of ``keys``.

    If no such object parses, fall back to a per-key regular expression (see the module docstring). Returns a dict, which may
    be empty; values are whatever JSON gave (str, int, float, list, None ...) or, in the fallback, stripped strings.
    """
    if not text:
        return {}
    if "</think>" in text:                      # reasoning before </think> is not part of the answer
        text = text.split("</think>")[-1]
    text = text.replace("\\_", "_")              # Markdown-escaped underscores in key names
    for cand in reversed(_objects(text)):
        for s in (cand, cand.replace("'", '"')):
            try:
                d = json.loads(s)
            except Exception:
                continue
            if isinstance(d, dict) and any(k in d for k in keys):
                return d
    d = {}
    for k in keys:
        m = re.findall(r'["\']?%s["\']?\s*[:=]\s*["\']?([^"\'\n,}]+)' % re.escape(k), text)
        if m:
            d[k] = m[-1].strip()
    return d


def _clean(v):
    return str(v).strip().strip('."').lower() if v is not None else ""


# ---------------------------------------------------------------- single labels

def norm_location(v):
    """Subcellular location -> one of ``LOC`` or None. "nuclear and cytoplasmic" and the like count as "both"."""
    t = _clean(v)
    if not t:
        return None
    if t in ("none", "no staining", "negative", "absent", "no", "n/a"):
        return "none"
    nuc = "nucle" in t
    cyt = "cyto" in t or "membran" in t
    if "both" in t or (nuc and cyt):
        return "both"
    if nuc:
        return "nuclear"
    if cyt:
        return "cytoplasmic/membranous"
    return None


def norm_intensity(v):
    """Staining intensity -> one of ``INT`` or None (exact words only, a few synonyms accepted)."""
    t = _clean(v)
    for lab, words in (("negative", ("negative", "none", "no staining", "absent", "0")),
                       ("weak", ("weak", "mild", "faint", "low", "1+")),
                       ("moderate", ("moderate", "medium", "intermediate", "2+")),
                       ("strong", ("strong", "intense", "high", "3+"))):
        if t in words:
            return lab
    return None


def norm_her2(v):
    """HER2 score -> one of ``HER2``, ``NA`` ("not assessable") or None."""
    t = _clean(v)
    if not t:
        return None
    if any(w in t for w in ("not assessable", "unassessable", "cannot be", "can't be", "not evaluable", "n/a")):
        return NA
    m = re.fullmatch(r"(?:her2)?\s*(?:score)?\s*:?\s*([0-3])\s*\+?", t)
    if m:
        return "0" if m.group(1) == "0" else m.group(1) + "+"
    return None


def norm_assess(v):
    """Assessability status -> one of ``ASSESS`` or None. Only string values are accepted."""
    if not isinstance(v, str):
        return None
    t = _clean(v).replace("tumour", "tumor").replace("-", " ")
    t = {"no tumor cell": "no tumor cells", "no tumor": "no tumor cells", "not assessible": "not assessable",
         "unassessable": "not assessable", "non assessable": "not assessable"}.get(t, t)
    return t if t in ASSESS else None


def norm_count(v):
    """Cell count -> int in 0..5000 or None. Integral floats (12.0) and digit strings ("12", "12.0") are accepted."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        try:
            x = float(v)
        except OverflowError:                  # an integer with hundreds of digits
            return None
    else:
        m = re.fullmatch(r"\d+(?:\.0+)?", _clean(v))
        if not m:
            return None
        x = float(m.group(0))
    if x != x or x in (float("inf"), float("-inf")):       # e.g. 1e999 parses to infinity
        return None
    return int(x) if x == int(x) and 0 <= x <= 5000 else None


def norm_ki67(v):
    """Percentage -> float in 0..100 or None. Numbers and strings such as "35", "35.5 %" are accepted."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        try:
            x = float(v)
        except OverflowError:                  # guard added in the port; the original raised here
            return None
    else:
        m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*%?", _clean(v))
        if not m:
            return None
        x = float(m.group(1))
    return x if 0 <= x <= 100 else None


def norm_mihc_cells(v):
    """Stained cell type on the restained sections -> one of ``MIHC_CELLS`` or None."""
    t = _clean(v)
    if not t:
        return None
    if t in ("none", "no cells", "no staining", "negative", "n/a"):
        return "none"
    lym = "lymph" in t or "t cell" in t or "t-cell" in t
    epi = "epithel" in t or "tumor" in t or "tumour" in t or "carcinoma" in t or "squamous" in t
    if "both" in t or (lym and epi):
        return "both"
    if lym:
        return "lymphocytes"
    if epi:
        return "epithelial cells"
    return None


def norm_tps_na(text):
    """Reply to the declining question (TPS or "not assessable") -> ("abstain", None), ("number", x) or None (unparseable).

    Reads the ``tps_percent`` value: a number from 0 to 100 is a number; JSON null, an empty value or a phrase such as
    "not assessable", "cannot", "no tumor cells" is a decline.
    """
    if not text:
        return None
    t = text.split("</think>")[-1] if "</think>" in text else text
    d = extract(t, ["tps_percent"])
    if "tps_percent" not in d:
        return None
    v = d["tps_percent"]
    if v is None:
        return ("abstain", None)
    x = norm_ki67(v)
    if x is not None:
        return ("number", x)
    s = _clean(v)
    if s in ("", "null", "none", "n/a", "na") or any(w in s for w in ("not assess", "unassess", "cannot", "can't", "not evaluable",
                                                                    "not applicable", "no tumor", "no tumour", "indeterminate")):
        return ("abstain", None)
    return None


# ---------------------------------------------------------------- letters, lists and orders

def norm_choice(v, n=4):
    """Option letter -> upper-case letter among the first ``n`` or None. "A", "a", "(A)", "A." and "A:" are accepted."""
    if not isinstance(v, str):
        return None
    m = re.fullmatch(r"\(?([A-Za-z])\)?[.:]?", v.strip().strip('"'))
    if not m:
        return None
    c = m.group(1).upper()
    return c if ord(c) - 65 < n else None


def norm_choice_list(v, n=6):
    """Multiple-choice letters -> sorted tuple of distinct letters, () for an empty list or "none", None if any item is invalid.

    Accepts a JSON list (["A", "C"]) or a string ("A, C", "A and C"). One unrecognised item (e.g. "AC" or a letter beyond the
    ``n`` options) makes the whole answer unparseable.
    """
    if isinstance(v, (list, tuple)):
        parts = [str(x) for x in v]
    elif isinstance(v, str):
        s = v.strip().strip("[]").strip()
        if s.lower() in ("", "none", '""'):
            return ()
        parts = [p for p in re.split(r"[\s,;/]+", s) if p.strip().strip('"\'') and p.lower() != "and"]
    else:
        return None
    out = set()
    for p in parts:
        c = norm_choice(p.strip().strip("'\""), n)
        if c is None:
            return None
        out.add(c)
    return tuple(sorted(out))


def extract_letter_list(text, key, n):
    """Letter list stored under ``key`` -> as ``norm_choice_list``. If the JSON value is missing or is a string that starts with
    "[", fall back to a ``"key": [ ... ]`` regular expression on the text after the last ``</think>``."""
    d = extract(text or "", [key])
    v = d.get(key)
    if v is not None and not (isinstance(v, str) and v.lstrip().startswith("[")):
        return norm_choice_list(v, n)
    t = (text or "").split("</think>")[-1]
    m = re.findall(r'["\']?%s["\']?\s*[:=]\s*\[([^\]]*)\]' % re.escape(key), t)
    if m:
        return norm_choice_list(m[-1], n)
    return norm_choice_list(v, n) if v is not None else None


def extract_choice_list(text, n=6):
    """Letter list stored under ``answer`` (multiple-choice knowledge questions)."""
    d = extract(text or "", ["answer"])
    v = d.get("answer")
    if v is not None and not (isinstance(v, str) and v.lstrip().startswith("[")):
        return norm_choice_list(v, n)
    t = (text or "").split("</think>")[-1]
    m = re.findall(r'["\']?answer["\']?\s*[:=]\s*\[([^\]]*)\]', t)
    if m:
        return norm_choice_list(m[-1], n)
    return norm_choice_list(v, n) if v is not None else None


def norm_int_pair(v, n=6):
    """Two distinct integers from 1 to ``n`` -> sorted tuple, else None. [2, 5], ["2", "5"], "2, 5" and "2 and 5" are accepted."""
    if isinstance(v, (list, tuple)):
        parts = [str(x) for x in v]
    elif isinstance(v, str):
        parts = [p for p in re.split(r"[\s,;/\[\]]+", v) if p and p.lower() != "and"]
    else:
        return None
    out = set()
    for p in parts:
        m = re.fullmatch(r"\(?(\d+)\)?\.?", p.strip().strip("'\""))
        if not m or not 1 <= int(m.group(1)) <= n:
            return None
        out.add(int(m.group(1)))
    return tuple(sorted(out)) if len(out) == 2 else None


def norm_order(v, n=4):
    """A permutation of the first ``n`` letters -> tuple of letters (highest first), else None.
    ["B", "A", "D", "C"], "B, A, D, C", "B > A > D > C" and "BADC" are accepted."""
    if isinstance(v, (list, tuple)):
        parts = [str(x) for x in v]
    elif isinstance(v, str):
        s = v.strip().strip("[]")
        parts = [p for p in re.split(r"[\s,;/>\-]+", s) if p.strip().strip("'\"")]
        if len(parts) == 1 and re.fullmatch(r"[A-Za-z]{%d}" % n, parts[0].strip("'\"")):
            parts = list(parts[0].strip("'\""))
    else:
        return None
    out = [norm_choice(p.strip().strip("'\""), n) for p in parts]
    return tuple(out) if len(out) == n and None not in out and len(set(out)) == n else None


def extract_order(text, n=4):
    """Ranking stored under ``order``; same fallback as ``extract_letter_list``."""
    d = extract(text or "", ["order"])
    v = d.get("order")
    if v is not None and not (isinstance(v, str) and v.lstrip().startswith("[")):
        return norm_order(v, n)
    t = (text or "").split("</think>")[-1]
    m = re.findall(r'["\']?order["\']?\s*[:=]\s*\[([^\]]*)\]', t)
    if m:
        return norm_order(m[-1], n)
    return norm_order(v, n) if v is not None else None
