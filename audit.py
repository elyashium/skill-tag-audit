"""Score the supplied job tags and replay a proposed evidence check. Python 3.10+."""

import csv
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ALIASES = {
    "Excel": "Microsoft Excel",
    "Financial Modeling": "Financial Modelling",
    "JS": "JavaScript",
    "ML": "Machine Learning",
    "Node": "Node.js",
    "Postgres": "PostgreSQL",
}
# Only for the sensitivity check. These broader labels lose specificity.
BROAD = {"API": "REST APIs", "Social Media": "Social Media Marketing"}


def key(s):
    return " ".join(s.split()).casefold()


def items(s):
    return [v.strip() for v in s.split(";") if v.strip()]


def join(values):
    return "; ".join(sorted(values, key=key))


def read(name):
    with (ROOT / "data" / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def index(rows):
    by_id = {row["jd_id"]: row for row in rows}
    if len(by_id) != len(rows) or "" in by_id:
        raise ValueError("Duplicate or empty jd_id")
    return by_id


def vocabulary(skills, aliases):
    lookup = {key(s): s for s in skills}
    if "" in lookup or len(lookup) != len(skills):
        raise ValueError("Duplicate or empty skill")
    for alias, skill in aliases.items():
        if skill not in skills or key(alias) in lookup:
            raise ValueError(f"Invalid alias {alias} -> {skill}")
        lookup[key(alias)] = skill
    return lookup


def normalize(raw, lookup):
    """Unique concepts mapped to their first raw spelling, including invalid tags."""
    predictions = {}
    for tag in items(raw):
        predictions.setdefault(lookup.get(key(tag), key(tag)), tag)
    return predictions


def score(pred, required, preferred, skills):
    present = set(pred)
    right = present & required
    optional = present & preferred
    extra = present - required - preferred
    wrong = optional | extra
    missing = required - present

    def raw(subset):
        return join(pred[s] for s in subset)

    return {
        "right": raw(right),
        "wrong": raw(wrong),
        "missing": join(missing),
        "wrong_preferred": raw(optional),
        "wrong_unrequested": raw(extra & skills),
        "wrong_unmapped": raw(extra - skills),
        "right_canonical": join(right),
        "tp": len(right),
        "fp": len(wrong),
        "fn": len(missing),
    }


# Conservative prototype for the supplied sentence formats. Uses only the JD text,
# vocabulary and model predictions. Unknown formats pass through for review.
REQUIRED = re.compile(
    r"(?:Required: |We need someone who knows |You must be comfortable with )(.+)"
    r"|You will use (.+) every day",
    re.IGNORECASE,
)
PREFERRED = re.compile(
    r"(?:Nice to have: |Bonus if you have used )(.+)|(.+) is a plus, not a must", re.IGNORECASE
)


def clauses(description):
    # A period within Node.js is not a sentence boundary.
    sentences = re.split(r"\.\s+", description.strip().removesuffix("."))
    found = []
    for i, sentence in enumerate(sentences):
        match = REQUIRED.fullmatch(sentence)
        if match:
            found.append((i, match[1] or match[2]))
    if len(found) != 1:
        return None
    i, required = found[0]
    if i + 1 >= len(sentences):
        return None
    bonus = PREFERRED.fullmatch(sentences[i + 1])
    if not bonus:
        return None
    # A second priority cue may change what the first list means.
    other = " ".join(sentences[:i] + sentences[i + 2 :])
    if re.search(
        r"\b(?:must|required|require|mandatory|essential|optional|preferred|bonus)\b"
        r"|\bnice to have\b|\bevery day\b|\ba plus\b",
        other,
        re.IGNORECASE,
    ):
        return None
    return re.split(r", | and ", required), [bonus[1] or bonus[2]]


def evidence_filter(description, pred, lookup):
    spans = clauses(description)
    if spans is None:
        return pred, "review"
    req, pref = ({lookup.get(key(s)) for s in group} for group in spans)
    if None in req | pref or req & pref:
        return pred, "review"
    return {s: raw for s, raw in pred.items() if s in req}, "checked"


def summary(rows):
    tp, fp, fn = (sum(row[k] for row in rows) for k in ("tp", "fp", "fn"))

    def pct(n, d):
        return round(100 * n / d, 2) if d else None

    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "predicted": tp + fp,
        "target": tp + fn,
        "precision_pct": pct(tp, tp + fp),
        "recall_pct": pct(tp, tp + fn),
        "miss_pct": pct(fn, tp + fn),
        "jobs": len(rows),
        "jobs_with_wrong": sum(bool(r["fp"]) for r in rows),
        "jobs_with_miss": sum(bool(r["fn"]) for r in rows),
        "exact_jobs": sum(r["fp"] == r["fn"] == 0 for r in rows),
    }


def reference_sets(row, skills):
    """Validate priority and vocabulary before comparing a job with predictions."""
    required = items(row["required"])
    preferred = items(row["preferred"])
    combined = set(required + preferred)
    if not required or not preferred or not combined <= skills:
        raise ValueError(f"Missing or unknown reference skill for {row['jd_id']}")
    if len(combined) != len(required) + len(preferred):
        raise ValueError(f"Duplicate or conflicting priority for {row['jd_id']}")
    return set(required), set(preferred)


def run():
    jobs = index(read("job-descriptions-tagged.csv"))
    gold = index(read("reference.csv"))
    if set(jobs) != {f"JD{i:03}" for i in range(1, 51)} or jobs.keys() != gold.keys():
        raise ValueError("Expected the same 50 job IDs in both files")
    names = [r["skill"] for r in read("skill-list.csv")]
    lookup = vocabulary(names, ALIASES)
    strict = vocabulary(names, {})
    loose = vocabulary(names, ALIASES | BROAD)
    skills = set(names)
    scenarios = {
        k: [] for k in ("required", "include_preferred", "no_aliases", "accept_broad", "filtered")
    }
    counts = Counter(listed_skills=len(skills), accepted_aliases=len(ALIASES))
    for jd, job in sorted(jobs.items()):
        ref = gold[jd]
        req, pref = reference_sets(ref, skills)
        raw = job["model_tags"]
        pred = normalize(raw, lookup)
        kept, status = evidence_filter(job["description"], pred, lookup)
        row = {
            "jd_id": jd,
            **score(pred, req, pref, skills),
            "required": ref["required"],
            "preferred": ref["preferred"],
            "model_tags": raw,
            "filter_status": status,
            "filter_kept_canonical": join(kept),
            "description": job["description"],
        }
        scenarios["required"].append(row)
        scenarios["include_preferred"].append(score(pred, req | pref, set(), skills))
        scenarios["no_aliases"].append(score(normalize(raw, strict), req, pref, skills))
        scenarios["accept_broad"].append(score(normalize(raw, loose), req, pref, skills))
        scenarios["filtered"].append(score(kept, req, pref, skills))
        counts.update(
            raw_tags=len(items(raw)),
            raw_outside_list=sum(t not in skills for t in items(raw)),
            preferred_total=len(pref),
            review_jobs=int(status == "review"),
        )
        for k in ("wrong_preferred", "wrong_unrequested", "wrong_unmapped"):
            counts[k] += len(items(row[k]))
            counts["jobs_" + k] += int(bool(row[k]))
        counts["jobs_unsupported"] += int(bool(row["wrong_unrequested"] or row["wrong_unmapped"]))
        counts["jobs_preferred_and_miss"] += int(bool(row["wrong_preferred"] and row["missing"]))
    metrics = {k: summary(rows) for k, rows in scenarios.items()}
    metrics["diagnostics"] = dict(counts)
    return scenarios["required"], metrics


if __name__ == "__main__":
    labels, metrics = run()
    with (ROOT / "labels.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=labels[0].keys())
        writer.writeheader()
        writer.writerows(labels)
    report = json.dumps(metrics, indent=2)
    (ROOT / "metrics.json").write_text(report + "\n", encoding="utf-8", newline="\n")
    print(report)
