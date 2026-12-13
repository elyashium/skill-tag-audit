"""Build the anonymous ZIP with python package_submission.py (pypdf and ReportLab required)."""

import json
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent
TARGET = ROOT / "skill-tag-audit.zip"
FILES = (
    "report.pdf",
    "labels.csv",
    "README.md",
    "audit.py",
    "test_audit.py",
    "make_report.py",
    "metrics.json",
    "data/reference.csv",
    "data/job-descriptions-tagged.csv",
    "data/skill-list.csv",
)


def check_pdf(folder):
    pdf = PdfReader(folder / "report.pdf")
    if len(pdf.pages) != 1 or pdf.metadata.author or list(pdf.pages[0].images):
        raise ValueError("Expected one page, no author and no embedded images.")
    text = " ".join(pdf.pages[0].extract_text().split())
    results = json.loads((folder / "metrics.json").read_text(encoding="utf-8"))
    m, alt, d = (results[k] for k in ("required", "include_preferred", "diagnostics"))
    expected = [
        f"PRECISION {100 * m['tp'] / m['predicted']:.1f}% {m['tp']}/{m['predicted']} tags correct",
        f"MISS RATE {100 * m['fn'] / m['target']:.1f}% {m['fn']}/{m['target']} requirements missed",
        f"RECALL {100 * m['tp'] / m['target']:.1f}% {m['tp']}/{m['target']} requirements found",
        f"Exact matches rose from {m['exact_jobs']} to {results['filtered']['exact_jobs']} of {m['jobs']} jobs",
        f"{100 * alt['tp'] / alt['predicted']:.1f}% precision ({alt['tp']}/{alt['predicted']})",
        f"{100 * alt['fn'] / alt['target']:.1f}% miss rate ({alt['fn']}/{alt['target']})",
        f"{d['jobs_preferred_and_miss']} of {d['jobs_wrong_preferred']} jobs",
        "OpenAI Codex",
    ]
    for phrase in expected:
        if phrase not in text:
            raise ValueError(f"Report is missing {phrase!r}")
    return text + str(pdf.metadata)


def verify(candidate, folder):
    if candidate.stat().st_size > 25_000_000:
        raise ValueError("Archive exceeds the portal limit")
    with ZipFile(candidate) as z:
        if z.testzip() or z.namelist() != list(FILES):
            raise ValueError("Invalid archive or unexpected files")
        z.extractall(folder)
        for name in FILES:
            content = check_pdf(folder) if name == "report.pdf" else z.read(name).decode("utf-8")
            if re.search(r"(?i)(?:\b[a-z]:[\\/]|/(?:home|users)/|[\w.+-]+@[\w.-]+\.\w+)", content):
                raise ValueError(f"Check {name} for local paths or email addresses")
        for args in (("-m", "unittest", "-v"), ("audit.py",), ("make_report.py",)):
            subprocess.run(
                [sys.executable, "-B", *args], cwd=folder, check=True, stdout=subprocess.DEVNULL
            )
        for name in ("labels.csv", "metrics.json", "report.pdf"):
            if (folder / name).read_bytes() != z.read(name):
                raise ValueError(f"Rebuilt {name} differs from its archived copy")
        check_pdf(folder)


def package():
    with TemporaryDirectory(dir=ROOT) as tmp:
        candidate = Path(tmp) / TARGET.name
        with ZipFile(candidate, "w") as z:
            for name in FILES:
                src = ROOT / name
                entry = ZipInfo(name)  # Stable timestamp and no local file metadata.
                entry.external_attr = 0o100644 << 16
                z.writestr(entry, src.read_bytes(), compress_type=ZIP_DEFLATED)
        verify(candidate, Path(tmp) / "extracted")
        candidate.replace(TARGET)
    print(f"Verified {TARGET.name} ({TARGET.stat().st_size:,} bytes). All rebuilt outputs match.")


if __name__ == "__main__":
    package()
