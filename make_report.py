"""Render the one-page audit. All counts come from the same run as labels.csv."""

import sys
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

from audit import ROOT, items, run

INK = "#142932"
TEAL = "#006859"
RUST = "#A64125"
MUTED = "#475D64"
LINE = "#C8D4D3"
SANS = "Helvetica"
BOLD = "Helvetica-Bold"
SERIF = "Times-Bold"
WIDTH, HEIGHT = A4
LEFT, RIGHT = 37, WIDTH - 37
SPAN = RIGHT - LEFT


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
    predicted, target = m["predicted"], m["target"]
    if wrong <= missed or filtered["tp"] != correct or filtered["fn"] != missed:
        raise ValueError("Review the recommendation against the changed results.")

    destination.parent.mkdir(parents=True, exist_ok=True)
    c = Canvas(str(destination), pagesize=A4, invariant=1)
    c.setAuthor("")
    c.setTitle(f"Skill tag audit | {jobs} synthetic job descriptions")
    c.setCreator("ReportLab")

    def text(x, y, s, size=10.5, font=SANS, colour=INK, align_right=False):
        width = stringWidth(s, font, size)
        if align_right:
            x -= width
        if x < LEFT - 0.1 or x + width > RIGHT + 0.1 or y > HEIGHT - 18:
            raise ValueError(f"Text exceeds the margins: {s}")
        c.setFont(font, size)
        c.setFillColor(HexColor(colour))
        c.drawString(x, HEIGHT - y, s)

    def block(x, y, w, h, colour):
        c.setFillColor(HexColor(colour))
        c.rect(x, HEIGHT - y - h, w, h, fill=1, stroke=0)

    def paragraph(x, y, s, *, width=None, size=10.5, leading=14, colour=INK):
        line = ""
        for word in s.split():
            trial = (line + " " + word).strip()
            if stringWidth(trial, SANS, size) > (width or RIGHT - x):
                text(x, y, line, size, SANS, colour)
                y += leading
                line = word
            else:
                line = trial
        text(x, y, line, size, SANS, colour)
        return y

    text(LEFT, 36, "SKILL TAG AUDIT", 9, BOLD, TEAL)
    text(
        RIGHT,
        36,
        f"{jobs} SYNTHETIC INTERNSHIPS    /    {d['listed_skills']} LISTED SKILLS",
        8.5,
        BOLD,
        MUTED,
        True,
    )
    block(LEFT, 46, SPAN, 1.25, INK)
    text(LEFT, 81, f"Only {exact} of {jobs} jobs had exactly the right tags", 26, SERIF)
    text(
        LEFT,
        102,
        "Using every tag to screen applicants could rule out students who meet all the requirements.",
        11.4,
        SANS,
        MUTED,
    )

    for i, (name, n, denominator, detail, colour) in enumerate(
        [
            ("PRECISION", correct, predicted, "tags correct", TEAL),
            ("RECALL", correct, target, "requirements found", TEAL),
            ("MISS RATE", missed, target, "requirements missed", RUST),
        ]
    ):
        x = LEFT + i * (SPAN + 12) / 3
        text(x, 132, name, 8.8, BOLD, colour)
        text(x, 161, f"{100 * n / denominator:.1f}%", 25, BOLD, colour)
        text(x, 178, f"{n}/{denominator} {detail}", 9.8)

    # One segment per distinct job outcome. Every posting appears exactly once.
    both = m["jobs_with_wrong"] + m["jobs_with_miss"] - (jobs - exact)
    x = LEFT
    outcomes = [
        (exact, "exact", TEAL),
        (m["jobs_with_wrong"] - both, "extra tags only", "#486177"),
        (both, "both errors", "#984732"),
        (m["jobs_with_miss"] - both, "misses only", "#BF8139"),
    ]
    for n, _, colour in outcomes:
        width = SPAN * n / jobs
        block(x, 198, width - 1, 8, colour)
        x += width
    captions = [f"{n} {name}" for n, name, _ in outcomes]
    widths = [stringWidth(s, BOLD, 9.7) + 12 for s in captions]
    gap = (SPAN - sum(widths)) / (len(outcomes) - 1)
    x = LEFT
    for caption, width, (_, _, colour) in zip(captions, widths, outcomes):
        block(x, 217, 6, 6, colour)
        text(x + 12, 223, caption, 9.7, BOLD)
        x += width + gap

    text(LEFT, 253, "How the tags were judged", 16.8, SERIF)
    y = paragraph(
        LEFT,
        271,
        "Each tag was treated as a screening requirement. It earned credit if it matched a listed skill that "
        "the job explicitly required or used daily. An unmatched requirement was a miss. A tagged preference "
        "was wrong for screening, and leaving it out carried no penalty. Titles alone supplied no evidence.",
    )
    y = paragraph(
        LEFT,
        y + 19,
        f"Each job-skill pair counted once. Matching ignored case and extra spaces and allowed "
        f"{d['accepted_aliases']} aliases, including JS for JavaScript and Excel for Microsoft Excel. "
        "Broader terms and unknown tags earned no credit.",
    )
    y = paragraph(
        LEFT,
        y + 19,
        f"Counting preferences too gives {100 * alt['tp'] / alt['predicted']:.1f}% precision "
        f"({alt['tp']}/{alt['predicted']}) and a {100 * alt['fn'] / alt['target']:.1f}% miss rate "
        f"({alt['fn']}/{alt['target']}).",
        colour=TEAL,
    )

    y += 32
    text(LEFT, y, "Where the model went wrong", 16.8, SERIF)
    text(RIGHT, y, f"{wrong} WRONG TAGS    /    {missed} MISSES", 8.5, BOLD, MUTED, True)
    for n, title, detail in [
        (
            d["wrong_unrequested"] + d["wrong_unmapped"],
            "Unsupported tags",
            (
                f"{d['wrong_unrequested']} tags were on the skill list but absent from the job, including SAP in JD004 "
                f"and Kubernetes in JD007. The other {d['wrong_unmapped']} had no valid mapping, including Leadership in JD003."
            ),
        ),
        (
            d["wrong_preferred"],
            "Preferences treated as requirements",
            (
                "The model tagged Zendesk in JD009, where it was a bonus, and missed it in JD029, where it was "
                f"required. In {d['jobs_preferred_and_miss']} of {d['jobs_wrong_preferred']} jobs with a tagged preference, "
                "the model also missed a requirement."
            ),
        ),
        (
            missed,
            "Requirements left out",
            (
                "The model omitted React in JD002 and both Interviewing and HR Operations in JD010. In JD023, "
                "it returned API. A student searching for the specific skill, REST APIs, could miss that role."
            ),
        ),
    ]:
        y += 16
        block(LEFT, y, SPAN, 0.6, LINE)
        text(LEFT, y + 24, str(n), 20, SERIF, RUST)
        text(LEFT + 41, y + 16, title, 10.9, BOLD)
        y = paragraph(LEFT + 41, y + 33, detail, size=10.4, leading=14.1)

    y += 21
    block(LEFT, y, SPAN, 1.3, TEAL)
    text(LEFT, y + 24, "Require evidence before using a tag to screen", 16.8, SERIF, TEAL)
    y = paragraph(
        LEFT,
        y + 42,
        f"Wrong tags outnumbered misses {wrong} to {missed}. The prototype keeps a tag only when the job names "
        f"the skill as required or used daily. On these same {jobs} jobs it removed {wrong - filtered['fp']} wrong "
        f"tags and kept all {correct} correct ones. It recovered none of the {missed} misses.",
    )
    y = paragraph(
        LEFT,
        y + 19,
        f"Exact matches rose from {exact} to {filtered['exact_jobs']} of {jobs} jobs. "
        f"The other {jobs - filtered['exact_jobs']} still had incomplete tags.",
        colour=TEAL,
    )
    y = paragraph(
        LEFT,
        y + 19,
        "The postings reuse sentence templates. Before rollout, compare both versions on the same independently "
        "labelled jobs with unfamiliar wording. Adopt the filter only if precision improves without reducing recall.",
    )
    if y > 754:
        raise ValueError(f"Review report length at {y}")
    block(LEFT, 772, SPAN, 0.65, LINE)
    paragraph(
        LEFT,
        788,
        "OpenAI Codex drafted the labels, code and text. It checked the labels against the descriptions, "
        "added the preference comparison and verified the figures against the saved CSV. No human edits are claimed.",
        size=8.6,
        leading=11.5,
        colour=MUTED,
    )
    c.showPage()
    c.save()


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "report.pdf")
