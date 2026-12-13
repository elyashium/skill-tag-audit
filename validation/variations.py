"""Paired stress tests. Each rendering has the same reference and the same proposed tags."""

from audit import ALIASES, items


def listing(skills):
    return ", ".join(skills[:-1]) + " and " + skills[-1]


def variants(row):
    required = items(row["required"])
    pref = row["preferred"]
    first, rest = required[0], listing(required[1:])
    full = listing(required)
    aliases = {v: k for k, v in ALIASES.items()}
    short = [aliases.get(k, k) for k in required]
    yield "as_supplied", row["description"]
    yield "split", f"Required: {rest}. Nice to have: {pref}. Applicants also need {first}."
    yield "reverse", f"Nice to have: {pref}. Required: {full}."
    yield (
        "bullets",
        "Must-have skills:\n- " + "\n- ".join(required) + f"\nPreferred skills:\n- {pref}",
    )
    yield "aliases", f"You'll need {listing(short)}. {aliases.get(pref, pref)} would be helpful."
    yield "one_sentence", f"Although {pref} would be helpful, the job calls for {full}."
    yield "negation", f"{pref} is not required. You need {full}."
    yield (
        "prose",
        f"To join us, bring experience with {first}. We also expect you to know {rest}. Familiarity with {pref} would be a plus.",
    )
