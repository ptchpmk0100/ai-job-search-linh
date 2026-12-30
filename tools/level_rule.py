"""Shared advisory level marker for quick-fit, ranking and digest ordering."""

import re


ABOVE_LEVEL_TITLE = re.compile(
    r"\b(?:senior|lead|principal|director|partner|vice\s+president|vp|svp|evp|avp|managing)\b|\bhead\s+of\b"
    r"|\b(?:team|bereichs|abteilungs|gruppen|projekt)?leiter(?:in)?\b|\bstellvertretende[rnm]?\b|\bgeschäftsführer(?:in)?\b"
    r"|\bprokurist(?:in)?\b|\bdeputy\b",
    re.I,
)
# "Assistant to the managing director/CEO" is an entry-level role, not a managing one.
ASSISTANT_TO_TOP = re.compile(
    r"\bassist(?:ant|enz|ent(?:in)?)\b[^,;()]{0,25}\b(?:managing\s+director|director|ceo|board|geschäftsführ\w*|vorstand\w*)",
    re.I,
)
ENTRY_PROGRAMME = re.compile(
    r"\b(?:intern|internship|praktik\w*|trainee|graduate|absolvent\w*|berufseinsteiger\w*|volontär\w*|"
    r"werkstudent\w*|working\s+student|early\s+careers?|traineeprogramm\w*)\b",
    re.I,
)
# Two or more years of prior experience (Linh, 2026-12-11: "2+ years" is outside the focus). A range
# such as "0-2 years" or "up to 2 years" is not a requirement, so the number must not follow a dash or "up to".
_N = r"(?:[2-9]|\d{2,}|two|three|four|five|six|seven|eight|nine|ten|zwei|drei|vier|fünf|fuenf|sechs|sieben|acht|neun|zehn)"
_NOT_RANGE = r"(?<![\d–-])(?<!up\sto\s)(?<!bis\szu\s)(?<!max\.\s)(?<!maximal\s)"
SEVERAL_YEARS = re.compile(
    _NOT_RANGE + r"\b" + _N + r"(?:\s*[-–]\s*\d+)?\+?\s+years?\s+(?:of\s+)?(?:relevant\s+|professional\s+|work\s+|related\s+)?"
    r"(?:experience|work\s+experience)\b|"
    r"\b(?:several|multiple)\s+years?\s+(?:of\s+)?(?:relevant\s+|professional\s+)?experience\b|"
    r"\b(?:mindestens|min\.|ab|über)\s+" + _N + r"(?:\s*[-–]\s*\d+)?\+?\s+jahre?n?\s+(?:relevante\s+|einschlägige\s+)?(?:berufs|arbeits)?erfahrung\b|"
    r"\b" + _N + r"\+?\s+jahre?n?\s+(?:relevante\s+|einschlägige\s+)?berufserfahrung\b|"
    r"\bmehrjährige\w*\s+(?:relevante\s+)?(?:berufs)?erfahrung\b",
    re.I,
)
BRACKETED_SENIOR = re.compile(r"\(\s*senior\s*\)", re.I)


def is_above_target_level(job: dict) -> bool:
    """Whether a posting is above Linh's target level; the digest lists it, never scores it."""
    title = BRACKETED_SENIOR.sub("", str(job.get("title") or ""))
    title = ASSISTANT_TO_TOP.sub("", title)
    if ABOVE_LEVEL_TITLE.search(title):
        return True
    text = " ".join(str(job.get(field) or "") for field in ("title", "snippet"))
    if SEVERAL_YEARS.search(text) and not ENTRY_PROGRAMME.search(title):
        return True
    return False


def effective_above_level(entry: dict) -> bool:
    """A stored flag can only be raised by the current rule, never lowered by it.

    Entries stored under an older, narrower rule keep their flag; a posting the rule now catches is flagged too.
    """
    return bool(entry.get("above_target_level")) or is_above_target_level(entry)
