# Skill tag audit

Two customer support internships mention Zendesk. In **JD009**, it's a bonus. In **JD029**, it's a requirement. The model tagged Zendesk only for the first job.

That reversal matters if the board uses tags to screen applicants. Across 50 synthetic postings, the model got **150 of 200 tags right** and **missed 27 of 177 requirements**. Only 10 postings had exactly the right set of tags.

[One-page report](report.pdf) &nbsp; / &nbsp; [All 50 verdicts](labels.csv) &nbsp; / &nbsp; [Reference labels](data/reference.csv) &nbsp; / &nbsp; [Results as JSON](metrics.json)

## What went wrong

| Error | Count | Examples |
|---|---:|---|
| Unsupported tags | 30 | SAP in JD004 and Kubernetes in JD007 are valid skills those jobs never request. Leadership in JD003 has no entry in the vocabulary. |
| Preferences used as requirements | 20 | JD009 adds Zendesk and drops Microsoft Excel. JD029 adds Customer Support and drops Zendesk. |
| Missed requirements | 27 | JD002 omits React. JD010 drops two of its three daily skills, Interviewing and HR Operations. |

The first two rows account for all 50 wrong predictions. The third counts omissions. At the job level, 19 postings had only extra tags, 4 had only missing skills, and 17 had both. That last group explains why deleting bad tags can fix only part of the problem.

## Scoring decisions

The board's matching logic is unspecified. The main evaluation asks whether a tag is safe to use as an eligibility requirement. The [reference file](data/reference.csv) separates the skills each job requires or uses daily from the ones it calls a bonus, a plus or nice to have. An optional skill counts against precision if predicted and carries no penalty if omitted. A title or a typical duty alone cannot create a requirement.

Each job and skill counts once. The scorer ignores case, extra spaces and duplicates. It accepts six aliases in this dataset.

| Predicted form | Listed skill | Times seen |
|---|---|---:|
| Excel | Microsoft Excel | 5 |
| Financial Modeling | Financial Modelling | 4 |
| Node | Node.js | 4 |
| JS | JavaScript | 1 |
| ML | Machine Learning | 1 |
| Postgres | PostgreSQL | 1 |

Of 34 predictions outside the literal skill list, those aliases resolve 16. The remaining 18 count as wrong. A broader term can leave a specific requirement unmet. For example, JD023 gets one wrong tag for `API` and one miss for `REST APIs`. The same rule applies to `Social Media` and `Social Media Marketing` in JD045.

In [labels.csv](labels.csv), `right` and `wrong` preserve the model's spelling. Compare `right_canonical` and `missing` with `required` to reconstruct the target set. A blank cell means no skills in that category.

### How much does the definition matter?

Precision divides correct predictions by all predictions. The miss rate divides uncovered skills by all target skills. Recall is the share of targets found. Counts are pooled across jobs before division, with rounding only for display.

| Scoring rule | Precision | Miss rate |
|---|---:|---:|
| **Requirements only** | **150/200 (75.0%)** | **27/177 (15.3%)** |
| Include preferences for discovery | 170/200 (85.0%) | 57/227 (25.1%) |
| Require listed names without aliases | 134/200 (67.0%) | 43/177 (24.3%) |
| Also accept the two broader terms | 152/200 (76.0%) | 25/177 (14.1%) |

Including preferences makes precision look better and coverage worse. It gives the model credit for 20 more tags, but adds 50 targets. The predictions never changed.

## First change to test

Require a supporting phrase in a required or daily-use clause before a predicted tag can screen out a student. The [prototype](audit.py) reads the description, vocabulary and predictions. It has no access to the reference labels. When it cannot recognise the structure, it preserves the predictions and flags the job for review.

On the same 50 jobs, the filter removed all 50 wrong tags and preserved all 150 correct ones. Exact matches rose from **10 to 29**. The remaining 21 postings still had omissions because the filter cannot add skills.

All 50 descriptions follow a few sentence templates. A random split would put familiar wording on both sides. Before deployment, freeze the rules and compare both versions on independently labelled postings with unfamiliar phrasing, negations and alternatives. Include flagged cases, inspect rejected tags and require higher precision without a drop in recall. This audit measures tag quality. It contains no student outcomes.

## Reproduce the results

Python 3.10 or later is sufficient for scoring and tests. Run these from the project root.

```sh
python -m unittest -v
python audit.py
```

The tests check the original input hashes, reconstruct the skill sentences and recount the saved verdicts. The second command regenerates `labels.csv` and `metrics.json`. To rebuild the PDF, install ReportLab and run the renderer.

```sh
python -m pip install reportlab==5.1.0
python make_report.py
```

## Data and authorship

The supplied [job descriptions](https://www.insiderone.in/work-samples/ai-ml/job-descriptions-tagged.csv) and [54-skill vocabulary](https://www.insiderone.in/work-samples/ai-ml/skill-list.csv) are synthetic. [SkillSpan](https://aclanthology.org/2022.naacl-main.366/) informed the focus on explicit text, [ESCO](https://esco.ec.europa.eu/en/about-esco/escopedia/escopedia/non-preferred-term) the treatment of aliases, and [scikit-learn](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.precision_recall_fscore_support.html) the pooled metric definitions. The six mappings are specific to this audit.

OpenAI Codex drafted the reference labels, code and write-up. It checked the labels against the source text, added the alternative scoring rules and verified the reported counts from the saved CSV. No human edits or independent annotation are claimed.
