"""Offline integrity and counterexample tests for the supplementary evaluation."""

import csv
import json
import unittest

from audit import items, normalize, read
from validation.evaluate import FILES, LOOKUP, combined, external, stress
from validation.guard import evidence, guard
from validation.source import HERE, TOOLS, reference
from validation.variations import variants


class WordingTests(unittest.TestCase):
    def test_preserves_skill_inventory(self):
        with (HERE / "prose.csv").open(encoding="utf-8-sig", newline="") as f:
            rewrites = list(csv.DictReader(f))
        prose = {r["jd_id"]: r["description"] for r in rewrites}
        self.assertEqual(len(rewrites), 50)
        self.assertEqual(len(set(prose.values())), 50)
        for row in read("reference.csv"):
            expected = set(items(row["required"])) | {row["preferred"]}
            for name, text in [
                *list(variants(row | {"description": ""}))[1:],
                ("individual", prose[row["jd_id"]]),
            ]:
                with self.subTest(job=row["jd_id"], family=name):
                    self.assertEqual(set(evidence(text, LOOKUP)), expected)

    def test_frozen_failures_are_visible(self):
        data = stress()
        self.assertEqual(data["split"]["original"]["lost"], 43)
        self.assertEqual(data["one_sentence"]["candidate"]["lost"], 150)
        self.assertIsNone(data["one_sentence"]["candidate"]["precision_pct"])
        self.assertEqual(data["individual"]["cautious"]["review"], 29)
        self.assertEqual(data["individual"]["cautious"]["removed"], 43)
        for family, result in data.items():
            with self.subTest(family=family):
                self.assertEqual(result["raw"]["tp"], 150)
                self.assertEqual(result["cautious"]["lost"], 0)
                self.assertEqual(result["cautious"]["fn"], 27)
                self.assertEqual(result["cautious"]["jobs"], 50)

    def test_priority_mixture_preserves_evidence(self):
        tags = normalize("Python; SQL; CSS", LOOKUP)
        kept, status = guard("SQL would be helpful, but the work calls for Python.", tags, LOOKUP)
        self.assertEqual(set(kept), {"SQL", "Python"})
        self.assertEqual(status, "review")

    def test_protected_punctuation_and_boundaries(self):
        text = "Required: C++, Node.js, User Research and Postgres. Nice to have: JavaScript."
        tags = normalize(
            "C++; Node; Research; User Research; SQL; Postgres; Java; JavaScript", LOOKUP
        )
        kept, _ = guard(text, tags, LOOKUP, cautious=True)
        self.assertEqual(set(kept), {"C++", "Node.js", "User Research", "PostgreSQL"})

    def test_options_are_not_auto_approved(self):
        tags = normalize("Java; Python", LOOKUP)
        kept, status = guard(
            "Minimum qualifications:\nEither Java or Python.", tags, LOOKUP, cautious=True
        )
        self.assertEqual(kept, tags)
        self.assertEqual(status, "review")


class SourceTests(unittest.TestCase):
    def test_heading_control_on_paired_predictions(self):
        rows = combined("classify")
        removed = [
            (row["id"], skill)
            for row in rows
            for skill in set(items(row["raw"])) - set(items(row["cautious"]))
        ]
        self.assertEqual(len(removed), 25)
        self.assertTrue(all(r["hidden_cautious"] == r["raw"] for r in rows))
        self.assertTrue(all(r["original_review"] == "1" for r in rows))
        preferred = {(r["id"], s) for r in rows for s in items(r["preferred_only"])}
        self.assertLessEqual(set(removed), preferred)
        self.assertEqual(sum(not r["raw"] for r in combined("extract")), 199)

    def test_mentions_distinguish_preference_overlap(self):
        r = reference("HTML5 and C++", "C++ and JavaScript")
        self.assertEqual(r["minimum"], ["C++", "HTML"])
        self.assertEqual(r["preferred"], ["JavaScript"])
        self.assertTrue(reference("Python or SQL", "CSS")["ambiguous"])

    def test_targets_and_decisions(self):
        self.assertTrue(set(TOOLS) <= {r["skill"] for r in read("skill-list.csv")})
        for mode in FILES:
            rows = combined(mode)
            self.assertEqual(len(rows), 226)
            self.assertEqual(len({r["cluster"] for r in rows}), 222)
            self.assertEqual(sum(bool(r["screening_targets"]) for r in rows), 52)
            for r in rows:
                minimum = set(items(r["minimum_mentions"]))
                preferred = set(items(r["preferred_only"]))
                proposed = set(items(r["raw"]))
                self.assertLessEqual(set(items(r["screening_targets"])), minimum)
                self.assertFalse(minimum & preferred)
                self.assertLessEqual(proposed, set(TOOLS))
                if mode == "all_mentions":
                    self.assertEqual(proposed, minimum | preferred)
                for rule in ("original", "candidate", "cautious", "hidden_cautious"):
                    self.assertLessEqual(set(items(r[rule])), proposed)
                    self.assertIn(r[rule + "_review"], ("0", "1"))

    def test_recount_without_filter_or_scorer(self):
        results = json.loads((HERE / "results.json").read_text())
        self.assertEqual(stress(), results["wording"])
        for mode in FILES:
            rows = combined(mode)
            self.assertEqual(external(rows), results["public"][mode])
            for label, field in [
                ("section", "minimum_mentions"),
                ("screening", "screening_targets"),
            ]:
                expected = {(r["id"], s) for r in rows for s in items(r[field])}
                self.assertEqual(len(expected), 312 if label == "section" else 76)
                for rule, counts in results["public"][mode][label]["all"].items():
                    found = {(r["id"], s) for r in rows for s in items(r[rule])}
                    self.assertEqual(counts["tp"], len(found & expected))
                    self.assertEqual(counts["fp"], len(found - expected))
                    self.assertEqual(counts["fn"], len(expected - found))
                    self.assertEqual(counts["jobs"], 226)
                    self.assertEqual(
                        counts["review"], sum(int(r.get(rule + "_review", 0)) for r in rows)
                    )


if __name__ == "__main__":
    unittest.main()
