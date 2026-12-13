"""Optional replay from the public Google Job Skills CSV. No posting text is exported."""

import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
URL = "https://www.kaggle.com/api/v1/datasets/download/niyamatalmass/google-job-skills"
SHA = "f41a4ba262390c61ef46e67d3c2d80ba629c52dc1a3fbd31fcbcc3805bf295b6"
MODEL = "qwen2.5:3b-instruct"
DIGEST = "357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b"
TOOLS = [
    "AWS",
    "C++",
    "CSS",
    "Canva",
    "Docker",
    "Figma",
    "Git",
    "Google Analytics",
    "HTML",
    "Java",
    "JavaScript",
    "Jira",
    "Kubernetes",
    "Looker",
    "Microsoft Excel",
    "Node.js",
    "Pandas",
    "PostgreSQL",
    "Power BI",
    "PyTorch",
    "Python",
    "REST APIs",
    "React",
    "SAP",
    "SQL",
    "Tableau",
    "TypeScript",
    "WordPress",
    "Zendesk",
]
FORMS = {k: k for k in TOOLS} | {
    "Excel": "Microsoft Excel",
    "Postgres": "PostgreSQL",
    "JS": "JavaScript",
    "HTML5": "HTML",
    "CSS3": "CSS",
    "NodeJS": "Node.js",
    "Javascript": "JavaScript",
}
PATTERN = re.compile(
    r"(?<![\w+])(?:"
    + "|".join(map(re.escape, sorted(FORMS, key=len, reverse=True)))
    + r")(?![\w+])"
)
CHOICE = re.compile(
    r"\bor\b|\beither\b|\bincluding\b|such as|e\.g|one of|like |etc\b|equivalent|for example|/|i\.e\.",
    re.IGNORECASE,
)


def source(path=None):
    if path:
        content = Path(path).read_bytes()
    else:
        with urlopen(URL, timeout=60) as response, ZipFile(io.BytesIO(response.read())) as z:
            content = z.read("job_skills.csv")
    if hashlib.sha256(content).hexdigest() != SHA:
        raise ValueError("Unexpected source snapshot")
    return csv.DictReader(io.StringIO(content.decode("utf8")))


def pairs(path=None):
    seen = set()
    for number, record in enumerate(source(path), 1):
        a, b = (record[k + " Qualifications"].strip() for k in ("Minimum", "Preferred"))
        if not a or not b or (a, b) in seen:
            continue
        seen.add((a, b))
        combined = a + "\n" + b
        if re.search(r"@|https?://|[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]", combined):
            continue
        if not PATTERN.search(combined):
            continue
        yield f"G{number:04}", a, b


def reference(a, b):
    minimum = {FORMS[t] for t in PATTERN.findall(a)}
    preferred = {FORMS[t] for t in PATTERN.findall(b)} - minimum
    ambiguous = any(CHOICE.search(line) and PATTERN.search(line) for line in a.splitlines())
    return {"minimum": sorted(minimum), "preferred": sorted(preferred), "ambiguous": ambiguous}


def document(a, b):
    return f"Minimum qualifications:\n{a}\n\nPreferred qualifications:\n{b}"


def tagger(text, base, classify=False):
    schema = {
        "type": "object",
        "properties": {
            "skills": {"type": "array", "maxItems": 12, "items": {"type": "string", "enum": TOOLS}}
        },
        "required": ["skills"],
    }
    prompt = (
        "Extract only explicitly required technologies from the job posting below. "
        "Ignore preferred qualifications. Do not guess. If none are required, return an empty list. "
        "Use only these names: " + ", ".join(TOOLS) + '. Return JSON {"skills":["..."]}.\n\n' + text
    )
    if classify:
        # Different interface, same local model. Retrieve names from the entire
        # text, discarding positions and section membership before classification.
        names = sorted({FORMS[s] for s in PATTERN.findall(text)})
        schema = {
            "type": "object",
            "properties": {s: {"type": "boolean"} for s in names},
            "required": names,
            "additionalProperties": False,
        }
        prompt = (
            "For each technology below, decide whether the employer requires it individually. "
            "Respond true for a minimum requirement, false for a preference, example or one of several alternatives. "
            "Return a JSON object with one boolean per name.\nTechnologies: "
            + ", ".join(names)
            + "\n\nJob posting:\n"
            + text
        )
    payload = {
        "model": MODEL,
        "prompt": prompt,
        "stream": False,
        "format": schema,
        "keep_alive": "10m",
        "options": {"temperature": 0, "seed": 71, "num_ctx": 2048, "num_predict": 128},
    }
    request = Request(
        base + "/api/generate",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=180) as f:
        result = json.load(f)
    if result["prompt_eval_count"] >= 1920 or result.get("done_reason") != "stop":
        raise ValueError("Check context or generation length")
    answer = json.loads(result["response"])
    if classify:
        if sorted(answer) != names or not all(isinstance(v, bool) for v in answer.values()):
            raise ValueError("Incomplete classification")
        return [k for k in names if answer[k]]
    values = answer["skills"]
    if not set(values) <= set(TOOLS):
        raise ValueError("Invalid output")
    return sorted(set(values))


def predict(path, output, port, mode="extract"):
    if mode not in {"extract", "classify"}:
        raise ValueError(mode)
    base = f"http://127.0.0.1:{int(port)}"
    with urlopen(base + "/api/tags", timeout=30) as f:
        if not any(m["digest"] == DIGEST for m in json.load(f)["models"]):
            raise ValueError("The pinned local model is unavailable")
    output = Path(output)
    saved = json.loads(output.read_text()) if output.exists() else {}
    for i, (key, a, b) in enumerate(pairs(path), 1):
        if key in saved:
            continue
        saved[key] = tagger(document(a, b), base, mode == "classify")
        output.write_text(json.dumps(saved, indent=2) + "\n", encoding="utf8", newline="\n")
        if i % 20 == 0:
            print(i, "completed", flush=True)
    print("Complete", len(saved))


if __name__ == "__main__":
    predict(*sys.argv[1:])
