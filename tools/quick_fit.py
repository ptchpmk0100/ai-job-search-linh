#!/usr/bin/env python3
"""Deterministic quick-fit for /daily: label business and finance scope without hiding weak fits.

Mirrors job-scraper SKILL.md Step 3 and daily.md Step 3 so the model does not hand-write
store entries. Triage only: scoring still happens in /rank from the fetched posting text.
"""

import re
from datetime import date

from level_rule import is_above_target_level
from rank_state import parse_iso

MAX_AGE_DAYS = 60

WORKING_STUDENT = re.compile(
    r"werkstudent|working student|studentische[rn]?\s+(?:hilfskraft|mitarbeiter\w*|aushilfe)|"
    r"wissenschaftliche\s+hilfskraft|student\s+(?:assistant|worker)", re.I)
INTERNSHIP = re.compile(r"praktik|\binterns?\b|internship", re.I)
MANDATORY = re.compile(r"pflichtpraktik|mandatory internship", re.I)
VOLUNTARY = re.compile(r"freiwillig|voluntary", re.I)
# Core targets since 2026-12-11 (Linh): finance (80%) and banking (20%), led by the MBA.
HIGH_TOPIC = re.compile(
    r"\binvestments?\b|investmentmanag|investmentanalyst|vermögensverwalt|vermoegensverwalt|portfolio|fondsmanag|"
    r"asset manage|wealth management|private equity|private debt|venture capital|equity research|credit research|"
    r"valuation|due diligence|corporate finance|m&a\b|merger|transaction services|capital markets|"
    r"financ|finanz|fp&a|controlling|controller|treasury|accounting|\baudit|\btax\b|steuer|"
    r"\besg\b|sustainable finance|sfdr|csrd|taxonomy|\brisk|risiko|regulatory reporting|"
    r"bank|credit|kredit|lending|\bloans?\b|\baml\b|\bkyc\b|fraud|financial crime|transaction monitoring|"
    r"fintech|payment|zahlungsverkehr",
    re.I,
)
# Adjacent business roles: still shown and scored when there is room.
MEDIUM_TOPIC = re.compile(
    r"strateg|business analy|consult|berat|corporate development|business development|geschäftsentwicklung|"
    r"geschaeftsentwicklung|intelligence|business performance|trainee|graduate (?:programme|program)|rotational|"
    r"chief of staff|geschäftsführung|\bpmo\b|project|projekt|change management|transformation|compliance|revision|"
    r"operations|operativ|process|prozess|operational excellence|continuous improvement|"
    r"production|produktion|plant|manufactur|fertigung|quality management|qualitätsmanagement|qualitaetsmanagement|"
    r"supply chain|lieferkette|demand plan|procurement|purchas|einkauf|einkäuf|einkaeuf|buyer|sourcing|supplier|logistic|logistik|category management|"
    r"order management|materials planner|disposition|import|export|"
    r"data analy|\bbi\b|reporting|berichtswesen|performance|\bkpi\b|data quality|pricing|"
    r"sales|vertrieb|marketing|market research|key account|customer success|account|product analy|digital business|"
    r"\bhr\b|human resources|personal|people|culture|talent|recruit|international mobility|regulatory|governance|"
    r"public affairs|policy|sustainab|nachhaltig|insurance|versicherung|real estate|immobilien|prüf|"
    r"\banalyst|analytics|\bbusiness\b|coordinator|koordinat",
    re.I,
)
# Unknown language levels flag; they never decide whether Linh sees a posting.
UNDECLARED_LANGUAGE = re.compile(
    r"(?:fluent|native|proficient|business[- ]level|fließend\w*|verhandlungssicher\w*|muttersprach\w*)\s+(?:in\s+)?"
    r"(?:french|spanish|polish|italian|dutch|danish|swedish|czech|portuguese|russian|turkish|arabic|chinese|japanese|"
    r"franz[öo]sisch|spanisch|polnisch|italienisch|niederl[äa]ndisch|d[äa]nisch|schwedisch|tschechisch|portugiesisch|"
    r"russisch|t[üu]rkisch)",
    re.I,
)

def current_label(entry: dict, today: date) -> str | None:
    """high / medium / low for a stored entry under today's rules, or None when it is an explicit exclusion.

    An entry stored today keeps its label (made from title and snippet). Older entries are judged again from
    the title, because the rules change between runs. Age, weak fit and a different business or finance area never return
    None: Linh decides what she sees.
    """
    fit, _status, reason = classify({"title": entry.get("title"), "snippet_only": entry.get("snippet_only")}, today)
    if reason in ("working-student-only", "mandatory-internship-only"):
        return None
    if entry.get("first_seen") == today.isoformat() and entry.get("status") != "skipped":
        return entry.get("fit") or fit
    return fit


def classify(job: dict, today: date) -> tuple[str, str, str]:
    """Return (fit, status, reason); only explicit scope exclusions are skipped."""
    text = " ".join(str(job.get(f) or "") for f in ("title", "snippet"))
    snippet_only = bool(job.get("snippet_only"))

    def result(fit: str, status: str, reason: str) -> tuple[str, str, str]:
        return fit, ("skipped" if snippet_only else status), reason

    if WORKING_STUDENT.search(text) and not INTERNSHIP.search(text):
        return "low", "skipped", "working-student-only"
    if MANDATORY.search(text) and not VOLUNTARY.search(text):
        return "low", "skipped", "mandatory-internship-only"
    posted = parse_iso(job.get("date"))
    if posted is not None and (today - posted).days > MAX_AGE_DAYS:
        return result("low", "new", "posting-age-flag")
    if HIGH_TOPIC.search(text):
        reason = "internship-type-check" if INTERNSHIP.search(text) and not (VOLUNTARY.search(text) or MANDATORY.search(text)) else "core-focus"
        if UNDECLARED_LANGUAGE.search(text):
            reason = "language-requirement-flag"
        return result("high", "new", reason)
    if MEDIUM_TOPIC.search(text):
        reason = "internship-type-check" if INTERNSHIP.search(text) and not (VOLUNTARY.search(text) or MANDATORY.search(text)) else "business-or-adjacent"
        if UNDECLARED_LANGUAGE.search(text):
            reason = "language-requirement-flag"
        return result("medium", "new", reason)
    return result("low", "new", "outside-business-scope-visible")
