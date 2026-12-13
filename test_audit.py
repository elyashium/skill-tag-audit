"""Run with python -m unittest -v from the extracted submission directory."""

import csv
import hashlib
import json
import unittest
from pathlib import Path

import audit


class SavedResults(unittest.TestCase):
    """Independently recount what a reviewer sees in the delivered files."""

    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parent
        with (root / "labels.csv").open(encoding="utf-8", newline="") as f:
            cls.rows = list(csv.DictReader(f))
        cls.results = json.loads((root / "metrics.json").read_text(encoding="utf-8"))

    def test_each_verdict_against_inputs(self):
        self.assertEqual(list(self.rows[0])[:4], ["jd_id", "right", "wrong", "missing"])
        self.assertEqual([r["jd_id"] for r in self.rows], [f"JD{i:03}" for i in range(1, 51)])
        jobs = {r["jd_id"]: r for r in audit.read("job-descriptions-tagged.csv")}
        refs = {r["jd_id"]: r for r in audit.read("reference.csv")}
        vocab = {r["skill"] for r in audit.read("skill-list.csv")}
        for row in self.rows:
            jd = row["jd_id"]
            with self.subTest(jd=jd):
                for field in ("description", "model_tags"):
                    self.assertEqual(row[field], jobs[jd][field])
                for field in ("required", "preferred"):
                    self.assertEqual(row[field], refs[jd][field])

                def tags(field, record=row):
                    words = [s.strip() for s in record[field].split(";") if s.strip()]
                    self.assertEqual(len(words), len(set(words)), field)
                    return set(words)

                # All raw tags in this fixture have standard casing and spacing.
                required, preferred = tags("required"), tags("preferred")
                pred = {t: audit.ALIASES.get(t, t) for t in tags("model_tags")}
                right = {t for t, name in pred.items() if name in required}
                self.assertEqual(tags("right"), right)
                self.assertEqual(tags("wrong"), pred.keys() - right)
                self.assertEqual(tags("right_canonical"), {pred[t] for t in right})
                self.assertEqual(tags("missing"), required - set(pred.values()))
                groups = [
                    tags(k) for k in ("wrong_preferred", "wrong_unrequested", "wrong_unmapped")
                ]
                self.assertEqual(groups[0], {t for t in pred if pred[t] in preferred})
                self.assertEqual(
                    groups[1], {t for t in pred if pred[t] in vocab - required - preferred}
                )
                self.assertEqual(groups[2], {t for t in pred if pred[t] not in vocab})
                self.assertEqual(set.union(*groups), tags("wrong"))
                self.assertEqual(sum(map(len, groups)), len(tags("wrong")))
                for k, field in zip(("tp", "fp", "fn"), ("right", "wrong", "missing")):
                    self.assertEqual(int(row[k]), len(tags(field)))

    def test_pooled_metrics_from_cells(self):
        def total(k):
            return sum(len(r[k].split(";")) for r in self.rows if r[k])

        tp, fp, fn = map(total, ("right", "wrong", "missing"))
        predicted, target = total("model_tags"), total("required")
        self.assertEqual((tp, fp, fn, predicted, target), (150, 50, 27, 200, 177))
        self.assertEqual(tp + fp, predicted)
        self.assertEqual(tp + fn, target)
        m = self.results["required"]
        for k, num, den in (
            ("precision_pct", tp, predicted),
            ("recall_pct", tp, target),
            ("miss_pct", fn, target),
        ):
            self.assertEqual(m[k], round(100 * num / den, 2))
        for field, expected in (
            ("wrong_unmapped", 18),
            ("wrong_unrequested", 12),
            ("wrong_preferred", 20),
        ):
            self.assertEqual(total(field), expected)
            self.assertEqual(self.results["diagnostics"][field], expected)
        hits = total("wrong_preferred")
        inclusive = self.results["include_preferred"]
        self.assertEqual(
            (inclusive["tp"], inclusive["fn"], inclusive["target"]),
            (tp + hits, fn + total("preferred") - hits, target + total("preferred")),
        )

    def test_job_counts_and_overlap(self):
        wrong, missed, bonus = (
            {r["jd_id"] for r in self.rows if r[k]} for k in ("wrong", "missing", "wrong_preferred")
        )
        observed = (len(wrong), len(missed), len(self.rows) - len(wrong | missed))
        self.assertEqual(observed, (36, 21, 10))
        self.assertEqual(
            (len(wrong - missed), len(wrong & missed), len(missed - wrong)), (19, 17, 4)
        )
        self.assertEqual(self.results["filtered"]["exact_jobs"], len(self.rows) - len(missed))
        self.assertEqual(
            observed,
            tuple(
                self.results["required"][k]
                for k in ("jobs_with_wrong", "jobs_with_miss", "exact_jobs")
            ),
        )
        self.assertEqual((len(bonus), len(bonus & missed)), (20, 9))
        self.assertEqual(
            self.results["diagnostics"]["jobs_preferred_and_miss"], len(bonus & missed)
        )

    def test_saved_outputs_are_current(self):
        rows, metrics = audit.run()
        self.assertEqual(self.rows, [{k: str(v) for k, v in row.items()} for row in rows])
        self.assertEqual(self.results, metrics)


class CorpusChecks(unittest.TestCase):
    def test_original_files(self):
        # Accept OS line-ending changes while keeping every field intact.
        for name, sha in {
            "job-descriptions-tagged.csv": "7822ec510c9fdc4435b7d29db01357386f4dfa125d86185485967b82b568867d",
            "skill-list.csv": "9f78f1822dce52cbe2492b54c70006fad7a77334e1b074411f4e28db982fcec2",
        }.items():
            b = (audit.ROOT / "data" / name).read_bytes().replace(b"\r\n", b"\n")
            self.assertIn(
                sha, [hashlib.sha256(x).hexdigest() for x in (b, b.replace(b"\n", b"\r\n"))]
            )

    def test_reference_against_original_text(self):
        # Reconstruct verbatim sentences independently of the filter's parser.
        jobs = audit.index(audit.read("job-descriptions-tagged.csv"))
        for row in audit.read("reference.csv"):
            jd = row["jd_id"]
            text = jobs[jd]["description"]
            skills = row["required"].split("; ")
            s = ", ".join(skills[:-1]) + " and " + skills[-1]
            p = row["preferred"]
            req = [
                f"Required: {s}.",
                f"You will use {s} every day.",
                f"We need someone who knows {s}.",
                f"You must be comfortable with {s}.",
            ]
            opt = [
                f"Nice to have: {p}.",
                f"Bonus if you have used {p}.",
                f"{p} is a plus, not a must.",
            ]
            self.assertEqual(sum(f" {a} {b} " in text for a in req for b in opt), 1, jd)

    def test_partitions_and_replay(self):
        rows, metrics = audit.run()
        self.assertEqual(len(rows), 50)
        for r in rows:

            def tags(k, record=r):
                return set(audit.items(record[k]))

            self.assertEqual(tags("right") | tags("wrong"), tags("model_tags"))
            self.assertFalse(tags("right") & tags("wrong"))
            self.assertEqual(tags("right_canonical") | tags("missing"), tags("required"))
            self.assertFalse(tags("right_canonical") & tags("missing"))
            self.assertEqual(
                tags("wrong"),
                tags("wrong_preferred") | tags("wrong_unmapped") | tags("wrong_unrequested"),
            )
            self.assertEqual(r["filter_status"], "checked")
            self.assertEqual(tags("filter_kept_canonical"), tags("right_canonical"))
        for name, expected in {
            "required": (150, 50, 27),
            "include_preferred": (170, 30, 57),
            "no_aliases": (134, 66, 43),
            "accept_broad": (152, 48, 25),
            "filtered": (150, 0, 27),
        }.items():
            self.assertEqual(tuple(metrics[name][k] for k in ("tp", "fp", "fn")), expected)

    def test_duplicate_job(self):
        with self.assertRaises(ValueError):
            audit.index([{"jd_id": "JD001"}] * 2)

    def test_title_cannot_override_preference(self):
        rows, _ = audit.run()
        rows = audit.index(rows)
        self.assertEqual(rows["JD029"]["wrong_preferred"], "Customer Support")
        self.assertEqual(rows["JD038"]["wrong_preferred"], "Machine Learning")


class EdgeCases(unittest.TestCase):
    def setUp(self):
        self.skills = {r["skill"] for r in audit.read("skill-list.csv")}
        self.lookup = audit.vocabulary(self.skills, audit.ALIASES)

    def test_case_spaces_alias_duplicate_and_unknown(self):
        pred = audit.normalize(
            " JS ; javaScript;  Excel; Microsoft   Excel; ;Foo; foo", self.lookup
        )
        self.assertEqual(pred, {"JavaScript": "JS", "Microsoft Excel": "Excel", "foo": "Foo"})

    def test_broader_terms_leave_exact_requirement_missing(self):
        pred = audit.normalize("API; Social Media; Communication", self.lookup)
        req = {"REST APIs", "Social Media Marketing", "Written English"}
        row = audit.score(pred, req, set(), self.skills)
        self.assertEqual((row["tp"], row["fp"], row["fn"]), (0, 3, 3))

    def test_exact_terms_and_punctuation(self):
        pred = audit.normalize("R; Node; C++; Java; JS; SQL; Research; Postgres", self.lookup)
        text = "Required: C++, Node.js, JavaScript, PostgreSQL and User Research. Nice to have: R."
        kept, status = audit.evidence_filter(text, pred, self.lookup)
        self.assertEqual(status, "checked")
        self.assertEqual(set(kept), {"C++", "Node.js", "JavaScript", "PostgreSQL"})

    def test_unknown_format_flags_review(self):
        pred = audit.normalize("Python; SQL", self.lookup)
        for text in (
            "SQL not required. Python would help.",
            "Required: SQL or Python. Nice to have: R.",
            "Required: SQL. Nice to have: SQL.",
            "Required: SQL. Required: Python. Nice to have: R.",
            "Required: SQL. Nice to have: R. Python is also mandatory.",
            "Required: SQL. Nice to have: R. Bonus if you have used Python.",
        ):
            self.assertEqual(audit.evidence_filter(text, pred, self.lookup), (pred, "review"))

    def test_invalid_alias_table(self):
        for mapping in ({"SQL": "Python"}, {"Py": "Nonexistent"}):
            with self.assertRaises(ValueError):
                audit.vocabulary(self.skills, mapping)

    def test_no_predictions(self):
        row = audit.score({}, {"Python"}, {"R"}, self.skills)
        self.assertIsNone(audit.summary([row])["precision_pct"])
        self.assertEqual(audit.summary([row])["miss_pct"], 100)


if __name__ == "__main__":
    unittest.main()
