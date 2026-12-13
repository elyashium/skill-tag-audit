# Skill tag audit

Two customer support internships mention Zendesk. In **JD009**, it's a bonus. In **JD029**, it's a requirement. The supplied tags include Zendesk only for the first job.

That reversal matters if the board uses tags to screen applicants. Across 50 synthetic postings, **150 of 200 tags were correct** and **27 of 177 requirements were missing**. Only 10 postings had exactly the right set of tags.

[One-page report](report.pdf) &nbsp; / &nbsp; [All 50 verdicts](labels.csv) &nbsp; / &nbsp; [Reference labels](data/reference.csv) &nbsp; / &nbsp; [Results as JSON](metrics.json)

The audit scores the `model_tags` column in the [supplied CSV](data/job-descriptions-tagged.csv). The assignment does not name the skill-tagging model. Only the separate public-posting experiment uses new predictions from Qwen2.5 3B Instruct.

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

In [labels.csv](labels.csv), `right` and `wrong` preserve the spelling in `model_tags`. Compare `right_canonical` and `missing` with `required` to reconstruct the target set. A blank cell means no skills in that category.

### How much does the definition matter?

Precision divides correct predictions by all predictions. The miss rate divides uncovered skills by all target skills. Recall is the share of targets found. Counts are pooled across jobs before division, with rounding only for display.

| Scoring rule | Precision | Miss rate |
|---|---:|---:|
| **Requirements only** | **150/200 (75.0%)** | **27/177 (15.3%)** |
| Include preferences for discovery | 170/200 (85.0%) | 57/227 (25.1%) |
| Require listed names without aliases | 134/200 (67.0%) | 43/177 (24.3%) |
| Also accept the two broader terms | 152/200 (76.0%) | 25/177 (14.1%) |

Including preferences makes precision look better and coverage worse. It counts 20 more tags as correct, but adds 50 targets. The predictions never changed.

## What changed after testing

**Check the full posting before using a tag to screen a student.** There were 50 wrong predictions and 27 missed requirements. Checking existing tags can address the first problem. It cannot fill in omissions.

The [original filter](audit.py) kept all 150 correct tags, removed all 50 wrong ones and raised exact matches from 10 to 29. Then a simple edit broke it. Moving the first requirement into its own sentence on every job cost the filter **43 correct tags**. It had treated one list as exhaustive.

The [revision](validation/guard.py) looks throughout the text. It suggests removing a tag when it finds no recognised mention or only explicit preference evidence. It keeps ambiguous mentions for review. The simulation counts suggested removals as removed and leaves unresolved tags in the score. No reviewer corrections are assumed.

On [50 individual rewrites](validation/prose.csv), the revision kept 150 correct tags, removed 43 wrong ones and left 7 wrong ones. Precision rose from 150/200 (75.0%) to 150/157 (95.5%). Recall stayed at 150/177 (84.7%). **29 of 50 jobs still called for review.** The proposed tags stayed fixed to isolate the filter's response to wording. The original skill tagger was unavailable for new predictions.

### Separate check on public postings

The [supplementary evaluation](validation/protocol.md) uses 226 distinct qualification pairs from the [Google Job Skills collection](https://www.kaggle.com/datasets/niyamatalmass/google-job-skills). The source separates minimum and preferred qualifications. The screening labels also distinguish required tools from alternatives. Qwen2.5 3B Instruct supplied new predictions locally. These results do not enter the assignment scores.

The original filter sent every public case to review without changing a tag. Qwen's first run returned nothing on 199 of the 226 postings, so a second run asked it to judge each named technology. The revised check then removed 25 wrong tags and kept all 47 correct ones. Precision rose from 47/239 to 47/214, while recall stayed at 47/76. Hiding section headings from the filter eliminated the entire gain.

Mentioning a tool in a minimum qualification does not make it compulsory. In G0078, JavaScript was required, while Java and C++ were options. The first run's filtered output kept all three. An applicant who knows JavaScript could still be screened out for lacking Java.

Use the check to help a reviewer find questionable tags. Do not let it automatically reject a student. The data contain no applications or student outcomes.

## Reproduce the results

Python 3.10 or later is sufficient for scoring and tests. Run these from the project root.

```sh
python -m unittest -v
python audit.py
python -m validation.evaluate
```

The tests check the original input hashes, reconstruct the skill sentences and recount the saved verdicts. The second command regenerates `labels.csv` and `metrics.json`. The third runs the wording tests and scores the archived public decisions offline. [Replay instructions](validation/protocol.md) cover the optional source download and local inference. To rebuild the PDF, install ReportLab and run the renderer.

```sh
python -m pip install reportlab==5.1.0
python make_report.py
```

## Data and authorship

An AI coding assistant drafted the labels, code and report. After the split-sentence test exposed 43 lost tags, the assistant revised the filter to check the whole posting and flag ambiguous cases for review.

The supplied [job descriptions](https://www.insiderone.in/work-samples/ai-ml/job-descriptions-tagged.csv) and [54-skill vocabulary](https://www.insiderone.in/work-samples/ai-ml/skill-list.csv) are synthetic. [SkillSpan](https://aclanthology.org/2022.naacl-main.366/) informed the focus on explicit text, [ESCO](https://esco.ec.europa.eu/en/about-esco/escopedia/escopedia/non-preferred-term) the treatment of aliases, and [scikit-learn](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.precision_recall_fscore_support.html) the pooled metric definitions. The six mappings are specific to this audit.
