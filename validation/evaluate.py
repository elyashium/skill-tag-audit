"""Recount saved decisions offline, or replay the rules against the pinned source."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
from random import Random

from audit import (
    ALIASES,
    evidence_filter,
    items,
    join,
    normalize,
    read,
    run,
    summary,
    vocabulary,
)

from .guard import guard
from .source import HERE, TOOLS, document, pairs, reference
from .variations import variants

LOOKUP = vocabulary([r["skill"] for r in read("skill-list.csv")], ALIASES)
RULES = ("raw", "original", "candidate", "cautious")
TARGETS = HERE / "targets.csv"
FILES = {
    "extract": HERE / "decisions.csv",
    "classify": HERE / "classification.csv",
    "all_mentions": HERE / "mentions.csv",
}


def decisions(text, pred):
    original = evidence_filter(text, pred, LOOKUP)
    candidate = guard(text, pred, LOOKUP, cautious=False)
    cautious = guard(text, pred, LOOKUP)
    out = {}
    for rule, (kept, status) in zip(RULES, ((pred, "unfiltered"), original, candidate, cautious)):
        if not kept.keys() <= pred.keys():
            raise ValueError("A filter added a prediction")
        out[rule] = join(kept)
        if rule != "raw":
            out[rule + "_review"] = int(status == "review")
    return out


def counts(rows, rule, field):
    scored = []
    for row in rows:
        predicted = set(items(row[rule]))
        before = set(items(row["raw"]))
        target = set(items(row[field]))
        if not predicted <= before:
            raise ValueError(row["id"])
        scored.append(
            {
                "tp": len(predicted & target),
                "fp": len(predicted - target),
                "fn": len(target - predicted),
                "review": int(row.get(rule + "_review", 0)),
                "lost": len((before - predicted) & target),
                "removed": len((before - predicted) - target),
            }
        )
    result = summary(scored)
    result["empty_jobs"] = sum(not r[rule] for r in rows)
    result["changed_jobs"] = sum(r[rule] != r["raw"] for r in rows)
    for k in ("lost", "removed", "review"):
        result[k] = sum(r[k] for r in scored)
    result["lost_cases"] = {
        r["id"]: join((set(items(r["raw"])) - set(items(r[rule]))) & set(items(r[field])))
        for r, s in zip(rows, scored)
        if s["lost"]
    }
    return result


def compare(rows, field, rules=RULES):
    return {rule: counts(rows, rule, field) for rule in rules}


def stress():
    scenarios = {}
    with (HERE / "prose.csv").open(encoding="utf-8-sig", newline="") as f:
        prose = {r["jd_id"]: r["description"] for r in csv.DictReader(f)}
    for row in run()[0]:
        pred = normalize(row["model_tags"], LOOKUP)
        for family, text in [*variants(row), ("individual", prose[row["jd_id"]])]:
            scenarios.setdefault(family, []).append(
                dict(id=row["jd_id"], targets=row["required"], **decisions(text, pred))
            )
    return {family: compare(rows, "targets") for family, rows in scenarios.items()}


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    result = {r["id"]: r for r in rows}
    if len(result) != len(rows):
        raise ValueError("Duplicate ID")
    return result


def replay(source, preds, targets):
    output = []
    if set(preds) != set(targets):
        raise ValueError("Prediction IDs do not match targets")
    for key, a, b in source:
        ref = reference(a, b)
        stored = targets[key]
        for field, src in (("minimum_mentions", "minimum"), ("preferred_only", "preferred")):
            if join(ref[src]) != join(items(stored[field])):
                raise ValueError(key)
        if int(stored["choice_marker"]) != ref["ambiguous"]:
            raise ValueError(key)
        if not set(preds[key]) <= set(TOOLS):
            raise ValueError("Out-of-scope prediction")
        pred = normalize(join(preds[key]), LOOKUP)
        row = {
            "id": key,
            "cluster": hashlib.sha256(" ".join(a.lower().split()).encode()).hexdigest()[:16],
        }
        row.update(decisions(document(a, b), pred))
        # Remove headers for the filter only. Preserve both blocks and all predictions.
        masked = decisions(a + "\n\n" + b, pred)
        row.update({"hidden_" + k: v for k, v in masked.items() if k != "raw"})
        output.append(row)
    if len(output) != len(targets):
        raise ValueError("Incomplete source")
    return output


def bootstrap(rows, field, rule):
    """Paired percentile interval for the precision change, clustered on minimum text."""
    groups = {}
    for r in rows:
        v = groups.setdefault(r["cluster"], [0, 0, 0, 0])
        gold = set(items(r[field]))
        for i, k in enumerate(("raw", rule)):
            tags = set(items(r[k]))
            v[2 * i] += len(tags & gold)
            v[2 * i + 1] += len(tags)
    units = list(groups.values())
    rng = Random(71)
    changes = []
    for _ in range(4000):
        a, b, c, d = map(sum, zip(*rng.choices(units, k=len(units))))
        if b and d:
            changes.append(100 * (c / d - a / b))
    changes.sort()
    return {
        "clusters": len(groups),
        "draws": len(changes),
        "precision_change_pp_95pct": [
            round(changes[int(p * (len(changes) - 1))], 2) for p in (0.025, 0.975)
        ],
    }


def external(rows):
    hidden = tuple("hidden_" + k for k in RULES[1:])
    out = {}
    for label, field in (("section", "minimum_mentions"), ("screening", "screening_targets")):
        out[label] = {
            "all": compare(rows, field, RULES + hidden),
            "positive": compare([r for r in rows if r[field]], field),
            "negative": compare([r for r in rows if not r[field]], field),
            "without_choice_markers": compare(
                [r for r in rows if r["choice_marker"] == "0"], field
            ),
            "uncertainty": bootstrap(rows, field, "cautious"),
        }
    out["by_evidence"] = {}
    for rule in ("raw", "cautious", "hidden_cautious"):
        totals = {"required": 0, "other_minimum": 0, "preferred_only": 0, "unmatched": 0}
        for row in rows:
            tags = set(items(row[rule]))
            required = set(items(row["screening_targets"]))
            minimum = set(items(row["minimum_mentions"]))
            preferred = set(items(row["preferred_only"]))
            totals["required"] += len(tags & required)
            totals["other_minimum"] += len(tags & (minimum - required))
            totals["preferred_only"] += len(tags & preferred)
            totals["unmatched"] += len(tags - minimum - preferred)
        out["by_evidence"][rule] = totals
    return out


def combined(mode="extract"):
    targets = table(TARGETS)
    saved = table(FILES[mode])
    if saved.keys() != targets.keys():
        raise ValueError("Unpaired predictions and references")
    return [r | saved[k] for k, r in targets.items()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source", help="Original CSV path, or 'download' for a checksum-verified download"
    )
    parser.add_argument(
        "--capture",
        type=Path,
        nargs=2,
        metavar=("EXTRACT", "CLASSIFY"),
        help="Create decisions from both raw local model runs",
    )
    args = parser.parse_args()
    if args.capture and not args.source:
        parser.error("Capture requires the source")
    if args.source:
        source = list(pairs(None if args.source == "download" else args.source))
        targets = table(TARGETS)
        for i, (mode, path) in enumerate(FILES.items()):
            if mode == "all_mentions":
                # Deliberately high-recall control. Only the unordered set is passed on.
                preds = {
                    k: items(r["minimum_mentions"]) + items(r["preferred_only"])
                    for k, r in targets.items()
                }
            elif args.capture:
                preds = json.loads(args.capture[i].read_text())
            else:
                preds = {k: items(r["raw"]) for k, r in table(path).items()}
            output = replay(source, preds, targets)
            if args.capture:
                with path.open("w", encoding="utf8", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=output[0])
                    w.writeheader()
                    w.writerows(output)
            if output != [
                {k: (int(v) if k.endswith("_review") else v) for k, v in r.items()}
                for r in table(path).values()
            ]:
                raise ValueError(f"Replayed decisions differ for {mode}")
    results = {"public": {mode: external(combined(mode)) for mode in FILES}, "wording": stress()}
    (HERE / "results.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf8", newline="\n"
    )
    public = [
        (mode + " " + target, results["public"][mode][target]["all"])
        for mode in FILES
        for target in ("section", "screening")
    ]
    for name, runs in (*public, *results["wording"].items()):
        print(
            name,
            " / ".join(
                f"{k}: {v['tp']} TP, {v['fp']} FP, {v['fn']} FN, {v['review']} review"
                for k, v in runs.items()
            ),
        )


if __name__ == "__main__":
    main()
