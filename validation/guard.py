"""A candidate replacement for the original evidence filter. Text and proposed tags only."""

import re
from functools import lru_cache

# Read headings as part of the posting. Do not pass section fields to this function.
HEADING = re.compile(
    r"^(?P<kind>minimum|required|essential|preferred|optional|desired|bonus|nice to have|must.have)"
    r"(?: (?:qualifications|skills|experience|requirements))?\s*[:\-]\s*(?P<body>.*)$",
    re.IGNORECASE,
)
OPTIONAL = re.compile(
    r"\b(?:nice to have|bonus|optional|preferred|a plus|an advantage|helpful|not (?:a must|required|necessary|essential)|"
    r"would be (?:useful|welcome)|no experience (?:in|with) .+ needed)\b",
    re.IGNORECASE,
)
REQUIRED = re.compile(
    r"\b(?:you must|must have|you need|you will need|you'll need|required|mandatory|essential|"
    r"every day|daily|we need|minimum qualifications)\b",
    re.IGNORECASE,
)
CHOICE = re.compile(r"\b(?:or|either|one of|such as|for example)\b|e\.g\.", re.IGNORECASE)
VERSIONS = {"html5": "HTML", "css3": "CSS", "nodejs": "Node.js"}


@lru_cache(maxsize=4)
def names(keys):
    # Match the whole skill, preferring longer names such as User Research.
    terms = [re.escape(k).replace(r"\ ", r"\s+") for k in sorted(keys, key=lambda k: (-len(k), k))]
    return re.compile(r"(?<![\w+])(?:" + "|".join(terms) + r")(?![\w+])", re.IGNORECASE)


def evidence(text, lookup, *, cautious=True):
    spellings = lookup | {k: v for k, v in VERSIONS.items() if v in lookup.values()}
    pattern = names(tuple(sorted(spellings)))
    result = {}
    section = None
    for line in text.splitlines():
        for fragment in re.split(r"(?<=[.!?;])\s+", line.strip()):
            fragment = fragment.strip(" \t*-")
            match = HEADING.match(fragment)
            section_here = section
            if match:
                section_here = match["kind"].lower() in {
                    "preferred",
                    "optional",
                    "desired",
                    "bonus",
                    "nice to have",
                }
                fragment = match["body"]
                if not fragment:
                    section = section_here
            if not fragment:
                continue
            optional = section_here is True or OPTIONAL.search(fragment)
            positive = section_here is False or REQUIRED.search(
                re.sub(r"not (?:required|necessary|essential)", "", fragment, flags=re.IGNORECASE)
            )
            mentions = list(pattern.finditer(fragment))
            # A free-text preference can govern just one item in a mixed sentence.
            # Only an explicit section boundary can safely scope a list of preferences.
            mixed = cautious and optional and section_here is None and len(mentions) > 1
            if mixed or (optional and positive) or CHOICE.search(fragment):
                state = "uncertain"
            elif optional:
                state = "optional"
            elif positive:
                state = "required"
            else:
                state = "uncertain"
            for token in mentions:
                key = " ".join(token.group().casefold().split())
                result.setdefault(spellings[key], set()).add(state)
    return result


def guard(description, pred, lookup, *, cautious=True):
    """Return proposed retained tags and a review flag. False replays the first draft."""
    states = evidence(description, lookup, cautious=cautious)
    kept = {}
    review = False
    for skill, raw in pred.items():
        matches = states.get(skill, set())
        if not matches or matches == {"optional"}:
            continue
        kept[skill] = raw
        if "required" not in matches:
            review = True
    return kept, "review" if review else "checked"
