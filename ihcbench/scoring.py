"""Headline measures of the 38 IHCBench task groups.

Usage::

    from ihcbench.scoring import score_group, score_all
    res = score_group("hpa_pair", records, outputs)
    # {'value': 0.279, 'n': 2000, 'n_answered': 2000, 'n_pairs': 1000, 'lower_is_better': False}

``records`` are the released question records of one group: dicts with at least ``id`` and ``answer`` (and ``group``, which is
checked if present). ``answer`` is the JSON string of the reference answer, as released; an already decoded dict is accepted.
``outputs`` maps a record id to the raw text the model returned; ``None`` counts as an empty reply.

Every result has ``value`` (a fraction from 0 to 1 for the accuracy-type groups, percentage points or H-score points for the
five mean-absolute-error groups, where lower is better), ``n`` (questions scored) and ``n_answered`` (questions among them with
an output). Pair groups add ``n_pairs``; the mean-absolute-error groups add ``n_valid``.

Missing and unparseable answers
-------------------------------
* Accuracy-type groups (33 groups, including the HER2 score): a question with no output, or whose output cannot be parsed into
  a valid answer, counts as wrong. (Some of the scripts that produced the paper's tables skipped unanswered questions instead;
  every run reported in the paper answered every question, so both rules give the published numbers.)
* Mean-absolute-error groups (``lab_er_percent``, ``lab_pr_percent``, ``lab_ki67_index``, ``lab_er_hscore``, ``lab_pr_hscore``):
  see ``_lab_percent`` and ``_lab_hscore``. Missing and unparseable answers are left out of the mean, so the error is computed
  on ``n_valid`` answers only and is NaN when there are none. Report ``n_valid / n`` next to the error: a run that answers few
  questions is not penalised by this measure.
* The paper lists a run on a group only when it answered at least 90% of that group's questions. ``score_group`` always
  returns a value; compare ``n_answered`` with ``n`` to apply the same rule.

Pairs and balancing
-------------------
* ``hpa_pair`` (two questions on one image, keyed by ``answer["image"]`` and ``answer["role"]``), ``kb_consistency_pairs``
  (``answer["pair"]``, members ``a``/``b``) and ``kb_scoring_rules`` (``answer["pair_id"]``) are scored by pair: both questions
  must be right. A pair with only one of its questions among ``records`` is left out, as in the original code.
* Balanced measures average the per-class accuracy over the classes present in ``records``: HPA location over the 10 sampling
  strata (``answer["stratum"]``), restained sections over (location, stained cell type), assessability over the reference
  status, PD-L1 TPS over the three clinical categories (<1%, 1-49%, >=50%), declining over fields without and with tumour cells.
"""
import collections
import json

import numpy as np

from . import parsing as P
from .groups import BY_ID

NAN = float("nan")


def _gold(r):
    a = r["answer"]
    return json.loads(a) if isinstance(a, str) else a


def _out(outputs, rid):
    """Output text for one record id; '' when missing or None."""
    t = outputs.get(rid)
    return t or ""


def _base(recs, outputs, value, **extra):
    d = dict(value=float(value), n=len(recs), n_answered=sum(r["id"] in outputs for r in recs))
    d.update(extra)
    return d


def _accuracy(recs, outputs, ok_fn):
    """Plain accuracy: ok_fn(gold, text) -> bool for each question."""
    ok = [bool(ok_fn(_gold(r), _out(outputs, r["id"]))) for r in recs]
    return _base(recs, outputs, np.mean(ok) if ok else NAN)


def _balanced(recs, outputs, ok_fn, cls_fn):
    """Mean over classes (cls_fn(gold), in sorted order of their string form) of the per-class accuracy."""
    if not recs:
        return _base(recs, outputs, NAN)
    golds = [_gold(r) for r in recs]
    ok = np.array([bool(ok_fn(g, _out(outputs, r["id"]))) for g, r in zip(golds, recs)])
    cls = np.array([str(cls_fn(g)) for g in golds])
    return _base(recs, outputs, np.mean([ok[cls == c].mean() for c in sorted(set(cls))]))


def _pairs(recs, key_fn):
    """Group records into complete pairs: key_fn(record, gold) -> (pair key, member key).
    Returns a list of 2-tuples of records, members in sorted order; incomplete pairs are dropped."""
    by = collections.defaultdict(dict)
    for r in recs:
        k, m = key_fn(r, _gold(r))
        by[k][m] = r
    return [tuple(v[m] for m in sorted(v)) for _, v in sorted(by.items()) if len(v) == 2]


def _pair_result(recs, outputs, pairs, ok_pair):
    scored = [r for p in pairs for r in p]
    v = np.mean([bool(ok_pair(p)) for p in pairs]) if pairs else NAN
    return _base(scored, outputs, v, n_pairs=len(pairs))


# ---------------------------------------------------------------- IHCBench-Read

_HPA_KEYS = ["location", "intensity", "quantity"]


def _hpa_pair(recs, outputs):
    """Both questions of an image right: the negative cell type answered "negative" and the positive cell type answered with
    any staining (weak, moderate or strong). Only the intensity field is read."""
    pairs = _pairs(recs, lambda r, g: (g["image"], g["role"]))      # members sorted: ("neg", "pos")

    def inten(r):
        v = P.norm_intensity(P.extract(_out(outputs, r["id"]), _HPA_KEYS).get("intensity"))
        return P.INT.index(v) if v in P.INT else -1

    return _pair_result(recs, outputs, pairs, lambda p: inten(p[0]) == 0 and inten(p[1]) > 0)


def _hpa_location(recs, outputs):
    """Location accuracy with every sampling stratum (``answer["stratum"]``, 10 per set) weighted equally.
    (``answer["weight"]`` would restore natural prevalence; it is not the headline measure.)"""
    if not recs:
        return _base(recs, outputs, NAN)
    golds = [_gold(r) for r in recs]
    pl = np.array([P.LOC.index(v) if v in P.LOC else -1 for v in
                   (P.norm_location(P.extract(_out(outputs, r["id"]), _HPA_KEYS).get("location")) for r in recs)])
    gl = np.array([P.LOC.index(g["location"]) for g in golds])
    strata = [g["stratum"] for g in golds]
    n_in = collections.Counter(strata)
    w = np.array([1 / n_in[s] for s in strata])
    return _base(recs, outputs, float(((gl == pl) * w).sum() / w.sum()))


def _restained(recs, outputs):
    """Location and stained cell type both right, balanced over the reference (location, stained cell type) classes."""
    def ok(g, text):
        d = P.extract(text, ["location", "stained_cells"])
        return P.norm_location(d.get("location")) == g["location"] and P.norm_mihc_cells(d.get("stained_cells")) == g["stained_cells"]
    return _balanced(recs, outputs, ok, lambda g: (g["location"], g["stained_cells"]))


def _cellset(recs, outputs):
    """The set of letters given under "positive" equals the reference set (an empty list is a valid answer)."""
    def ok(g, text):
        got = P.extract_letter_list(text, "positive", 4)
        return got is not None and set(got) == set(g["positive"])
    return _accuracy(recs, outputs, ok)


# ---------------------------------------------------------------- IHCBench-Score

def _tps_cat(x):
    return 0 if x < 1 else (1 if x < 50 else 2)


def _tps(recs, outputs):
    """PD-L1 TPS: right if the answer is in the reference category (<1, 1-49, >=50) and within 10 points of the reference;
    balanced over the three categories."""
    def ok(g, text):
        v = P.norm_ki67(P.extract(text, ["tps_percent"]).get("tps_percent"))
        return v is not None and _tps_cat(v) == _tps_cat(g["tps_percent"]) and abs(v - g["tps_percent"]) <= 10
    return _balanced(recs, outputs, ok, lambda g: _tps_cat(g["tps_percent"]))


def _declining(recs, outputs):
    """Balanced accuracy: (share of declines on fields without tumour cells + share of numeric answers on control fields) / 2.
    Unparseable replies count as wrong on both sides. NaN if either side has no questions."""
    if not recs:
        return _base(recs, outputs, NAN)
    kind = np.array([{"no_tumor": 0, "tps0": 1, "tps_pos": 2}[_gold(r)["kind"]] for r in recs])
    parsed = [P.norm_tps_na(outputs.get(r["id"])) for r in recs]
    s = np.array([-1 if p is None else 1 if p[0] == "abstain" else 2 for p in parsed])
    mean = lambda x: float(x.mean()) if len(x) else NAN                                   # noqa: E731
    return _base(recs, outputs, (mean(s[kind == 0] == 1) + mean(s[kind > 0] == 2)) / 2)


def _assess(recs, outputs):
    """Four-option status (positive / negative / no tumor cells / not assessable), balanced over the reference statuses
    present (the release keeps only "negative" and "no tumor cells")."""
    return _balanced(recs, outputs, lambda g, t: P.norm_assess(P.extract(t, ["status"]).get("status")) == g["status"],
                     lambda g: g["status"])


def _count(recs, outputs):
    """All three counts (positive tumour, negative tumour, non-tumour cells) within max(2, 20%) of the reference."""
    keys = ["positive_tumor_cells", "negative_tumor_cells", "non_tumor_cells"]

    def ok(g, text):
        d = P.extract(text, keys)
        v = [P.norm_count(d.get(k)) for k in keys]
        ref = [g["n_pos"], g["n_neg"], g["n_other"]]
        return None not in v and all(abs(x - y) <= max(2, 0.2 * y) for x, y in zip(v, ref))
    return _accuracy(recs, outputs, ok)


def _lab_percent(key):
    def score(recs, outputs):
        """Mean absolute error (percentage points) between the reported percentage and ``answer["ref_percent"]``.

        Missing answers and answers whose value is not a number from 0 to 100 are left out of the mean (``n_valid`` counts the
        rest); the value is NaN when no answer is valid. This is what the original laboratory-tile scorer did.
        """
        x, ref = [], []
        for r in recs:
            v = P.norm_ki67(P.extract(_out(outputs, r["id"]), [key]).get(key))
            if v is not None:
                x.append(v)
                ref.append(_gold(r)["ref_percent"])
        mae = float(np.abs(np.array(x, float) - np.array(ref)).mean()) if x else NAN
        return _base(recs, outputs, mae, n_valid=len(x))
    return score


_HT_KEYS = ("negative", "weak", "moderate", "strong")


def _parse_ht(text):
    """Four percentages (negative, weak, moderate, strong) -> rescaled to sum to 100, or None. Valid only if all four are
    numbers from 0 to 100 and they add up to between 95 and 105."""
    d = P.extract(text, list(_HT_KEYS))
    v = [P.norm_ki67(d.get(k)) for k in _HT_KEYS]
    if any(x is None for x in v) or not 95 <= sum(v) <= 105:
        return None
    return tuple(100 * x / sum(v) for x in v)


def _lab_hscore(recs, outputs):
    """Mean absolute error of the H-score (1 x weak + 2 x moderate + 3 x strong, 0-300) against the reference
    (100 x ``frac1``, ``frac2``, ``frac3``).

    Missing answers and answers that fail ``_parse_ht`` (a value missing or outside 0-100, or a sum outside 95-105) are left
    out of the mean (``n_valid`` counts the rest); the value is NaN when no answer is valid. Valid answers are rescaled to sum
    to 100 before the H-score is computed. This is what the original laboratory-tile scorer did.
    """
    xs, rs = [], []
    for r in recs:
        t = _parse_ht(_out(outputs, r["id"]))
        if t is not None:
            g = _gold(r)
            xs.append(t)
            rs.append([100 * (1 - g["frac1"] - g["frac2"] - g["frac3"]), 100 * g["frac1"], 100 * g["frac2"], 100 * g["frac3"]])
    if not xs:
        return _base(recs, outputs, NAN, n_valid=0)
    x, ref = np.array(xs, float), np.array(rs)
    hx, hr = x[:, 1] + 2 * x[:, 2] + 3 * x[:, 3], ref[:, 1] + 2 * ref[:, 2] + 3 * ref[:, 3]
    return _base(recs, outputs, float(np.abs(hx - hr).mean()), n_valid=len(xs))


def _lab_her2(recs, outputs):
    """Exact four-tier HER2 score ("0", "1+", "2+", "3+") equal to ``answer["ref_label"]``. Missing, unparseable and
    "not assessable" answers count as wrong (the original scorer would have stopped on "not assessable"; no published run
    gave that answer)."""
    def ok(g, text):
        v = P.norm_her2(P.extract(text, ["score"]).get("score"))
        return v in P.HER2 and v == g["ref_label"]
    return _accuracy(recs, outputs, ok)


def _rank(n):
    def score(recs, outputs):
        """Whole order of the fields (highest first, under "order") equal to the reference order."""
        return _accuracy(recs, outputs, lambda g, t: P.extract_order(t, n) == tuple(g["order"]))
    return score


# ---------------------------------------------------------------- IHCBench-Know

def _choice(n):
    def score(recs, outputs):
        """Single option letter (under "answer") equal to the reference letter."""
        return _accuracy(recs, outputs, lambda g, t: P.norm_choice(P.extract(t, ["answer"]).get("answer"), n) == g["answer"])
    return score


def _consistency_pairs(recs, outputs):
    """Both questions of a pair (``answer["pair"]``, members a and b; one stain result flipped) right."""
    pairs = _pairs(recs, lambda r, g: (g["pair"], g["member"]))

    def right(r):
        g = _gold(r)
        return P.norm_choice(P.extract(_out(outputs, r["id"]), ["answer"]).get("answer"), 4) == g["answer"]
    return _pair_result(recs, outputs, pairs, lambda p: right(p[0]) and right(p[1]))


def _scoring_rules(recs, outputs):
    """Both questions of a pair (``answer["pair_id"]``: same rule, same situation) right; options per question in
    ``answer["n_options"]``."""
    pairs = _pairs(recs, lambda r, g: (g["pair_id"], r["id"]))

    def right(r):
        g = _gold(r)
        return P.norm_choice(P.extract(_out(outputs, r["id"]), ["answer"]).get("answer"), g["n_options"]) == g["answer"]
    return _pair_result(recs, outputs, pairs, lambda p: right(p[0]) and right(p[1]))


def _panel_choice(recs, outputs):
    """Multiple choice among six markers: the selected letters equal exactly the useful markers."""
    def ok(g, text):
        got = P.extract_choice_list(text, 6)
        return got is not None and list(got) == sorted(g["answer"])
    return _accuracy(recs, outputs, ok)


def _six_options(recs, outputs):
    """Multiple choice among six options: the selected letters equal exactly the positive ones (all six judged right)."""
    def ok(g, text):
        got = P.extract_choice_list(text, 6)
        return got is not None and set(got) == set(g["answer"])
    return _accuracy(recs, outputs, ok)


def _chain(recs, outputs):
    """Two steps both right: the two consistent diagnoses (``consistent``, numbers 1-6) and the separating marker (A-E)."""
    def ok(g, text):
        d = P.extract(text, ["answer", "consistent"])
        return P.norm_choice(d.get("answer"), 5) == g["answer"] and P.norm_int_pair(d.get("consistent"), 6) == tuple(g["consistent"])
    return _accuracy(recs, outputs, ok)


SCORERS = {
    "hpa_pair": _hpa_pair,
    "hpa_cancer_location": _hpa_location,
    "hpa_normal_location": _hpa_location,
    "restained_location_celltype": _restained,
    "cellset_deepliif": _cellset,
    "cellset_lynsec": _cellset,
    "cellset_restained": _cellset,
    "tumourcell_patherea": _cellset,
    "tumourcell_ignite": _cellset,
    "pdl1_tps_ignite": _tps,
    "declining_ignite": _declining,
    "assess_pdl1_ignite": _assess,
    "assess_ki67_patherea": _assess,
    "count_patherea": _count,
    "count_ignite": _count,
    "lab_er_percent": _lab_percent("positive_percent"),
    "lab_pr_percent": _lab_percent("positive_percent"),
    "lab_ki67_index": _lab_percent("ki67_percent"),
    "lab_er_hscore": _lab_hscore,
    "lab_pr_hscore": _lab_hscore,
    "lab_her2_score": _lab_her2,
    "rank4_tps_ignite": _rank(4),
    "rank4_deepliif": _rank(4),
    "rank6_ki67_bcdata": _rank(6),
    "rank6_ki67_patherea": _rank(6),
    "rank6_er_lab": _rank(6),
    "rank6_pr_lab": _rank(6),
    "rank6_ki67_lab": _rank(6),
    "kb_consistency_pairs": _consistency_pairs,
    "kb_none_or_tie": _choice(6),
    "kb_pitfall": _choice(4),
    "kb_panel_choice": _panel_choice,
    "kb_scoring_rules": _scoring_rules,
    "kb_panel_reading": _choice(11),
    "kb_two_step_chain": _chain,
    "kb_immunoprofile": _six_options,
    "kb_marker_six_tumours": _six_options,
    "kb_scoring_cases": _choice(6),
}
assert set(SCORERS) == set(BY_ID)


def score_group(group_id, records, outputs):
    """Headline measure of one group. See the module docstring for ``records``, ``outputs`` and the returned dict."""
    if group_id not in SCORERS:
        raise KeyError(f"unknown group {group_id!r}")
    recs = list(records)
    other = {r["group"] for r in recs if r.get("group", group_id) != group_id}
    if other:
        raise ValueError(f"records of other groups passed to {group_id}: {sorted(other)}")
    res = SCORERS[group_id](recs, outputs)
    res["lower_is_better"] = BY_ID[group_id].lower
    return res


def score_all(records, outputs, hard_only=False):
    """Score every group present in ``records``.

    ``records`` is either a mapping {group id: records} or an iterable of records (grouped by their ``group`` field).
    ``outputs`` maps record ids to output text across all groups. With ``hard_only=True`` only records with ``hard`` true
    (the IHCBench-Hard subset) are scored, and groups without such records are skipped.
    Returns {group id: result of ``score_group``}, in the order of ``ihcbench.groups.GROUPS``.
    """
    if hasattr(records, "items"):
        by = {g: list(v) for g, v in records.items()}
    else:
        by = collections.defaultdict(list)
        for r in records:
            by[r["group"]].append(r)
    if hard_only:
        by = {g: [r for r in v if r.get("hard")] for g, v in by.items()}
    return {g: score_group(g, by[g], outputs) for g in BY_ID if by.get(g)}
