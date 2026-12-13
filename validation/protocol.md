# Validation protocol

The 50 internship cases use the supplied `model_tags` predictions. The assignment does not identify the original skill tagger. The public-posting tests use Qwen2.5 3B Instruct (Qwen).

## Results

**The revision helped with explicit structure. Its benefit disappeared on the named-tool test when the filter could no longer see the headings.** The original filter left every public prediction unchanged and flagged all 226 jobs. The revised filter still left many alternatives in the results. No automatic eligibility decisions are justified.

The source contains **312 tool mentions in minimum sections** across 125 of the 226 selected postings. Only **76** of those mentions, across 52 postings, were judged individually compulsory. The other 236 include alternatives and examples. A further 287 names appear only in preferred sections. Counts refer to distinct job-tool pairs. The tests below use identical inputs before and after filtering within each row.

| Screening interpretation | Precision before | Precision after | Recall both times | Flagged jobs |
|---|---:|---:|---:|---:|
| [Qwen extraction](decisions.csv) | 13/153 (8.5%) | 13/68 (19.1%) | 13/76 (17.1%) | 19/226 |
| [Qwen per named tool](classification.csv) | 47/239 (19.7%) | 47/214 (22.0%) | 47/76 (61.8%) | 93/226 |
| [All names, diagnostic control](mentions.csv) | 76/599 (12.7%) | 76/499 (15.2%) | 76/76 (100%) | 155/226 |

The 95% paired bootstrap intervals for the precision gain were **5.17 to 17.54 percentage points** for extraction and **1.17 to 3.89 points** for per-tool classification. These intervals exclude uncertainty about the labels. For example, in the extraction run, counting all minimum-section mentions as correct changes post-filter precision from 13/68 to 62/68. That gap is larger than the gain from filtering.

| Minimum-section interpretation | Precision before | Precision after | Recall both times |
|---|---:|---:|---:|
| Qwen extraction | 62/153 (40.5%) | 62/68 (91.2%) | 62/312 (19.9%) |
| Qwen per named tool | 168/239 (70.3%) | 168/214 (78.5%) | 168/312 (53.8%) |
| All names | 312/599 (52.1%) | 312/499 (62.5%) | 312/312 (100%) |

**Why the runs differ.** In the extraction run, 84 of the 85 removed tags had no recognised mention anywhere. The remaining removal was a preference. In G0579, the filter kept Python, removed unmentioned Pandas and used the preferred heading to rule out SQL. Without headings it kept SQL. In the per-tool run all candidates already occurred in the text. The revision removed 25 preference-only tags, leaving 121 non-compulsory minimum mentions and 46 preference-only tags. When the filter saw no headings, all 239 tags survived. Nothing in the filter recovered the 29 missing requirements.

**What still fails.** G0078 requires JavaScript while accepting a choice of other languages. The first run and its filtered output both include JavaScript, C++ and Java. In G0010 the filter eliminated ten unsupported names but still kept two alternatives as requirements. A high section score can hide exactly the kind of screening mistake the audit is designed to detect.

## Comparison design

The original code at revision `7a2c352` is the comparison filter. Preserve all 50 original verdicts. Compare no filter, that version, and the candidate in `guard.py` on identical predictions. The candidate looks for full skill names throughout the posting. Remove unmentioned tags and tags supported only by a clear preference. Keep uncertain mentions for review. It cannot add tags. A review keeps the unresolved predictions in the denominators. The decision criterion is higher pooled precision with no loss of correct tags. Report every loss and review volume even if the averages look good.

## External priority test

Use the public [Google Job Skills collection](https://www.kaggle.com/datasets/niyamatalmass/google-job-skills) (CC BY-NC-SA 4.0). The publisher separated minimum and preferred qualifications before this audit. These are independent labels at the **section** level. No human annotation of individual skills is assumed.

The pinned file has 1,250 records. Use only the two qualification fields. Drop empty pairs, identical stripped pairs, contact or URL markers and CJK text. Retain every pair mentioning a tool in the fixed 29-name subset in `source.py`. The scope avoids general disciplines and ambiguous single letters. Count whole written names and the listed variants. A minimum mention wins if both sections name the same tool. Include preference-only cases as negative controls. Report results separately for cases with and without minimum mentions. A minimum section can give examples or alternatives. Report a conservative subset excluding rows with choice, example or slash markers in tool-bearing minimum lines. Never interpret all minimum-section mentions as individually compulsory.

Run the local Qwen2.5 3B Instruct model with the fixed prompt, constrained vocabulary, seed and snapshot in `source.py`. It sees both original qualification blocks with their headings, no other fields, predictions or reference sets. Freeze both rules before inspecting its predictions. Compare the same proposed tags with the headings visible and removed from the filter input. The heading test measures use of structure and is not independent proof of understanding prose. The hidden-heading test does not rerun the tagger.

### Screening interpretation and generation log

The minimum-section score tests whether Qwen found names in that section. A stricter secondary score asks which names could actually screen out a student. Before inspecting Qwen predictions, an AI assistant reviewed the minimum lines containing tool names and recorded the individually required subset in `targets.csv`. Retain direct requirements and unqualified enumerations. Exclude examples, alternatives, slash-separated options and lists where any subset suffices. Retain separately required skills in the same sentence. For example, G0070 lists coding examples but asks for SQL separately. G0011 allows an alternative to SQL. Parenthetical lists can be debatable. No independent human reviewer verified the skill-level judgements. Keep all 226 pairs, including zero-target cases, under both interpretations.

The first generation attempt hit its token limit on record 23. It was discarded. The restart bounds the JSON array at 12 items for **every** job. The Qwen version, seed, query, subset and both filters stayed fixed. Only completion counts were inspected during labelling.

## Controlled tests

Keep the original model tags and reference sets fixed while varying the wording of every internship. Include a separate sentence with an additional requirement, different priorities and ordering, punctuation, bullet lists and natural prose. Keep results per wording family. These are paired checks of the filter. They do not increase the number of independent jobs or measure how the original model would retag rewritten text.

No external posting text, title, location or identity is part of the deliverable. Preserve source record numbers, skill-level decisions and aggregate counts. Report the frozen results even if the candidate fails.

## What failed in development

The original filter needs one specific ordering of requirement and preference sentences. On the split-sentence test it accepted the partial list and removed 43 correct predictions. The first full-text candidate could handle that case, but in a sentence mixing both priorities it marked everything optional. That wiped out all 150 correct predictions and left precision undefined. After seeing this failure, the cautious revision kept ambiguous multi-skill sentences for review. These are development checks, including the failures. After the change, the assistant rewrote each of the 50 descriptions to preserve its original targets. Those rewrites test sensitivity to wording and share their labels with the original sample.

| Wording, 50 postings per row | Original correct tags lost | Revised correct tags lost | Revised wrong tags left | Jobs flagged by revision |
|---|---:|---:|---:|---:|
| Supplied wording | 0 | 0 | 2 | 2 |
| First requirement moved to a separate sentence | 43 | 0 | 0 | 43 |
| Preference first | 0 | 0 | 0 | 0 |
| Bullet lists | 0 | 0 | 0 | 0 |
| Short names and different verbs | 0 | 0 | 0 | 0 |
| Both priorities in one sentence | 0 | 0 | 20 | 50 |
| Negated requirement | 0 | 0 | 0 | 0 |
| Requirements across several sentences | 0 | 0 | 0 | 50 |
| [Individually written versions](prose.csv) | 0 | 0 | 7 | 29 |

The two remaining wrong tags on the supplied text are Customer Support in JD029 and Machine Learning in JD038. Both are optional in the qualifications but appear in the role title. The revised check retains them for review. Its review count is the number of jobs with retained uncertain predictions. It does not include the work of inspecting proposed removals. The precision calculation assumes all proposed removals and no further reviewer changes.

## Interpreting the public runs

The original free extraction run produced no tags in 199 of 226 cases. Eight jobs produced 12 distinct names, the maximum allowed. This makes the pooled result sensitive to a few jobs. Two additional diagnostics ran on the same cases and labels after this issue was seen. Neither is a fresh holdout.

1. In the classification run, Qwen judged each matched technology individually. The candidate list contains names from both sections without their positions. Qwen still sees the full passage and its headings.
2. The all-mentions control starts with every named technology. Its recall is perfect by construction. It checks which names the rule would discard even if a tagger found every reference name.

Each decisions file has one row per source ID. `raw` is the unfiltered set. `original`, `candidate` and `cautious` are the retained names. The middle version is the failed first full-text revision. The `hidden_` columns remove both headings only for the filter. Review fields are zero or one. [Detailed counts](results.json) include removals, IDs of lost valid tags, empty predictions, results on positive and negative cases separately and a subset excluding choice markers. A blank precision or recall denominator yields null.

For uncertainty in the pooled precision change, resample the 222 unique minimum-text clusters with replacement 4,000 times (seed 71). Identical minimum text after whitespace and case normalisation stays together, even if the preferred field differs. Each draw uses the same sampled jobs for both filters. Report the 2.5th and 97.5th percentiles of paired differences in percentage points, skipping draws with undefined precision. This describes variation within the selected collection only. It cannot capture reference mistakes, shared templates across clusters or changes of employer.

## Reproduce the supplementary runs

From the project root, `python -m validation.evaluate` needs only Python. It reruns all wording tests and recomputes the aggregates from the saved decisions. To reapply the filters to the external text, run `python -m validation.evaluate --source download` or replace `download` with a local path to the original CSV. The SHA-256 check rejects a changed snapshot.

For new inference, use a scratch copy with a local Ollama server and the model digest in [source.py](source.py). Run the following with empty output paths. The last command replaces the local decision files. Model generation can differ across runtimes, so the recorded predictions are the reproducibility reference. The saved runs used Ollama 0.40.21 and Qwen2.5 3B Instruct Q4_K_M, seed 71, temperature zero, 2,048 context tokens and 128 output tokens.

```sh
python -m validation.source job_skills.csv extract.json 11434 extract
python -m validation.source job_skills.csv classify.json 11434 classify
python -m validation.evaluate --source job_skills.csv --capture extract.json classify.json
```

## Source credit

The public results and derived skill tables use [Google Job Skills](https://www.kaggle.com/datasets/niyamatalmass/google-job-skills) by Kaggle contributor niyamatalmass, collected from Google Careers. The source and derived public-data tables are shared under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Changes include filtering and deduplication, mapping tool names, scoring, and retaining IDs and tag sets without the posting text. A G-number is the 1-based CSV record number after the header. Neither the employer nor the dataset publisher evaluated the proposed filter.
