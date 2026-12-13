# Validation protocol

The original code at revision `7a2c352` is the comparison filter. Preserve all 50 original verdicts. Compare no filter, that version, and the candidate in `guard.py` on identical predictions. The candidate looks for full skill names throughout the posting. Remove unmentioned tags and tags supported only by a clear preference. Keep uncertain mentions for review. It cannot add tags. A review keeps the unresolved predictions in the denominators. The decision criterion is higher pooled precision with no loss of correct tags. Report every loss and review volume even if the averages look good.

## External priority test

Use the public [Google Job Skills collection](https://www.kaggle.com/datasets/niyamatalmass/google-job-skills) (CC BY-NC-SA 4.0). The publisher separated minimum and preferred qualifications before this audit. These are independent labels at the **section** level. No human annotation of individual skills is assumed.

The pinned file has 1,250 records. Use only the two qualification fields. Drop empty pairs, identical stripped pairs, contact or URL markers and CJK text. Retain every pair mentioning a tool in the fixed 29-name subset in `source.py`. The scope avoids general disciplines and ambiguous single letters. Count whole written names and the listed variants. A minimum mention wins if both sections name the same tool. Include preference-only cases as negative controls. Report results separately for cases with and without minimum mentions. A minimum section can give examples or alternatives. Report a conservative subset excluding rows with choice, example or slash markers in tool-bearing minimum lines. Never interpret all minimum-section mentions as individually compulsory.

Run the local Qwen2.5 3B Instruct model with the fixed prompt, constrained vocabulary, seed and snapshot in `source.py`. It sees both original qualification blocks with their headings, no other fields, predictions or reference sets. It is a different model from the one that supplied the internship tags. Freeze both rules before inspecting its predictions. Compare the same proposed tags with the headings visible and removed from the filter input. The heading test measures use of structure and is not independent proof of understanding prose. The hidden-heading test does not rerun the tagger.

### Screening interpretation and generation log

The minimum-section score tests whether the model found names in that section. A stricter secondary score asks which names could actually screen out a student. Before inspecting model predictions, Codex reviewed the minimum lines containing tool names and recorded the individually required subset in `targets.csv`. Retain direct requirements and unqualified enumerations. Exclude examples, alternatives, slash-separated options and lists where any subset suffices. Retain separately required skills in the same sentence. For example, G0070 lists coding examples but asks for SQL separately. G0011 allows an alternative to SQL. Parenthetical lists can be debatable. These are Codex judgements based on employer sections, not independently human-verified skill labels. Keep all 226 pairs, including zero-target cases, under both interpretations.

The first generation attempt hit its token limit on record 23. It was discarded. The restart bounds the JSON array at 12 items for **every** job. The model, seed, query, subset and both filters stayed fixed. Only completion counts were inspected during labelling.

## Controlled tests

Keep the original model tags and reference sets fixed while varying the wording of every internship. Include a separate sentence with an additional requirement, different priorities and ordering, punctuation, bullet lists and natural prose. Keep results per wording family. These are paired checks of the filter. They do not increase the number of independent jobs or measure how the original model would retag rewritten text.

No external posting text, title, location or identity is part of the deliverable. Preserve source record numbers, skill-level decisions and aggregate counts. Report the frozen results even if the candidate fails.
