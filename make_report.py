"""Render the one-page audit. All counts come from the same run as labels.csv."""

import sys
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

from audit import ROOT, items, run

WIDTH, HEIGHT = A4
MARGIN = 51
SPAN = WIDTH - 2 * MARGIN


def check_examples(rows):
    """Keep the written examples tied to the verdicts they illustrate."""
    by_id = {row["jd_id"]: row for row in rows}
    for jd, field, skill in [
        ("JD004", "wrong_unrequested", "SAP"),
        ("JD007", "wrong_unrequested", "Kubernetes"),
        ("JD003", "wrong_unmapped", "Leadership"),
        ("JD009", "wrong_preferred", "Zendesk"),
        ("JD009", "missing", "Microsoft Excel"),
        ("JD029", "wrong_preferred", "Customer Support"),
        ("JD029", "missing", "Zendesk"),
        ("JD002", "missing", "React"),
        ("JD010", "missing", "HR Operations"),
        ("JD010", "missing", "Interviewing"),
        ("JD023", "wrong_unmapped", "API"),
        ("JD023", "missing", "REST APIs"),
    ]:
        if skill not in items(by_id[jd][field]):
            raise ValueError(f"Review the {skill} example for {jd}")


def build(destination):
    rows, results = run()
    check_examples(rows)
    m, alt, filtered = (results[k] for k in ("required", "include_preferred", "filtered"))
    d = results["diagnostics"]
    jobs, exact = m["jobs"], m["exact_jobs"]
    correct, wrong, missed = m["tp"], m["fp"], m["fn"]
    predicted = m["predicted"]
    if wrong <= missed or filtered["tp"] != correct or filtered["fn"] != missed:
        raise ValueError("Review the recommendation against the changed results.")

    destination.parent.mkdir(parents=True, exist_ok=True)
    c = Canvas(str(destination), pagesize=A4, invariant=1)
    c.setAuthor("")
    c.setTitle(f"Skill tag audit | {jobs} synthetic job descriptions")
    c.setCreator("ReportLab")

    y = HEIGHT - 53

    def paragraph(content, *, size=11, leading=15.8, before=8, bold=False):
        nonlocal y
        style = ParagraphStyle(
            "body",
            fontName="Helvetica-Bold" if bold else "Helvetica",
            fontSize=size,
            leading=leading,
        )
        para = Paragraph(content, style)
        _, height = para.wrap(SPAN, HEIGHT)
        y -= before + height
        if y < 32:
            raise ValueError(f"Report exceeds one page at {content[:40]}")
        para.drawOn(c, MARGIN, y)

    def heading(title):
        paragraph(title, size=12, leading=15, before=15, bold=True)

    def rule():
        c.setLineWidth(0.45)
        c.setStrokeGray(0.6)
        c.line(MARGIN, y, WIDTH - MARGIN, y)

    paragraph(f"Skill tags in {jobs} job descriptions", size=17, leading=21, before=0, bold=True)
    paragraph(
        f"The model got {correct} of {predicted} tags right, but only {exact} of {jobs} postings had exactly "
        "the right set of skills. Using every tag to screen applicants could exclude qualified students."
    )

    heading("How the tags were checked")
    paragraph(
        f"A tag counted as correct if it matched one of the {d['listed_skills']} listed skills and the posting "
        "said the skill was required or used daily. A required skill without a matching tag counted "
        "as a miss. The job title alone was insufficient."
    )
    paragraph(
        "The main check assumes that students must meet every tag to qualify. Under that rule, tagging "
        "a bonus skill is an error and omitting it carries no penalty. The last column shows how the "
        "results change when optional skills also count."
    )
    paragraph(
        "Each skill counted once per job. Matching ignored case and extra spaces and accepted "
        f"{d['accepted_aliases']} equivalent names, including JS for JavaScript and Excel for Microsoft Excel. "
        "A broader term did not qualify."
    )

    # Put the two interpretations side by side, with counts beside every rate.
    def table_row(cells, header=False):
        nonlocal y
        c.setFont("Helvetica-Bold" if header else "Helvetica", 10.5)
        y -= 15
        for offset, cell in zip((0, 151, 325), cells):
            c.drawString(MARGIN + offset, y, cell)
        y -= 6

    y -= 12
    table_row(("Measure", "Required skills only", "Including preferences"), header=True)
    rule()
    for name, numerator, denominator in [
        ("Precision", "tp", "predicted"),
        ("Recall", "tp", "target"),
        ("Miss rate", "fn", "target"),
    ]:
        cells = [name]
        for score in (m, alt):
            n, total = score[numerator], score[denominator]
            cells.append(f"{100 * n / total:.1f}% ({n}/{total})")
        table_row(cells)
    rule()

    heading("Where the model went wrong")
    paragraph(
        f"<b>Unsupported tags ({d['wrong_unrequested'] + d['wrong_unmapped']}).</b> "
        f"The model added {d['wrong_unrequested']} listed skills that the jobs never asked for, "
        f"including SAP in JD004 and Kubernetes in JD007. Another {d['wrong_unmapped']} tags, "
        "including Leadership in JD003, had no match in the vocabulary."
    )
    paragraph(
        f"<b>Optional skills ({d['wrong_preferred']}).</b> The model tagged Zendesk in JD009, where it "
        "was a bonus, and missed it in JD029, where it was required. "
        f"In {d['jobs_preferred_and_miss']} of {d['jobs_wrong_preferred']} jobs with a tagged preference, "
        "the model also missed a requirement."
    )
    paragraph(
        f"<b>Missed requirements ({missed}).</b> The model left out React in JD002 and both Interviewing "
        "and HR Operations in JD010. In JD023 it returned API, which was too broad to count as REST APIs."
    )

    heading("What to change first")
    paragraph(
        f"Wrong tags were more frequent than misses ({wrong} versus {missed}). Before using a tag to screen "
        "students, check that the posting names the skill as required or used daily. "
        f"On these {jobs} jobs, this rule removed {wrong - filtered['fp']} wrong tags and kept all "
        f"{correct} correct ones. Exact matches rose from {exact} to {filtered['exact_jobs']} of {jobs} jobs. "
        f"The filter cannot recover the {missed} omitted skills."
    )
    paragraph(
        "The postings reuse the same phrases. To test whether the rule works elsewhere, compare both "
        "versions on the same independently labelled jobs with different wording. Keep the change only "
        "if precision improves without a drop in recall."
    )

    y -= 17
    rule()
    paragraph(
        "OpenAI Codex drafted the labels, code and report. It checked the labels against the descriptions, "
        "added the comparison for optional skills and verified the counts against the saved CSV.",
        size=9,
        leading=12,
        before=7,
    )
    c.showPage()
    c.save()


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "report.pdf")
