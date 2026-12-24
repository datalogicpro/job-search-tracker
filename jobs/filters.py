import html
import re

from django.conf import settings

from .sources.base import JobData

BLOCKED_COMPANIES = (
    "synergisticit",
    "hirefinity",
    "remote quest jobs",
)

SENIOR_TITLE_PATTERN = re.compile(
    r"\b(senior|sr\.?|staff|principal|lead|manager|director|head of|architect)\b",
    re.IGNORECASE,
)
JUNIOR_TITLE_PATTERN = re.compile(
    r"\b(junior|jr\.?|entry|entry-level)\b",
    re.IGNORECASE,
)
INELIGIBLE_TITLE_PATTERN = re.compile(
    r"\b(sales|presales|pre-sales|military only|skillbridge)\b",
    re.IGNORECASE,
)
DEVELOPER_TITLE_PATTERN = re.compile(
    r"\b(developer|engineer|engineering|programmer|software|backend|back-end)\b",
    re.IGNORECASE,
)
NON_SOFTWARE_ENGINEERING_PATTERN = re.compile(
    r"\b(chemical|mechanical|electrical|civil|materials?|manufacturing|industrial|"
    r"structural|aerospace|biomedical|environmental|petroleum|nuclear|production)\b",
    re.IGNORECASE,
)
SOFTWARE_PATTERN = re.compile(r"\bsoftware\b", re.IGNORECASE)
INTERNSHIP_PATTERN = re.compile(r"\bintern(ship)?s?\b", re.IGNORECASE)
UNPAID_PATTERN = re.compile(r"\bunpaid\b", re.IGNORECASE)

DEGREE_PATTERN = re.compile(
    r"\b(bachelor'?s?|b\.s\.|b\.a\.|bs/ba|ba/bs|undergraduate degree|"
    r"associate'?s? degree|a\.s\. degree|master'?s? degree|ph\.?d|"
    r"degree in (computer science|computer engineering|engineering|"
    r"information technology|software|mathematics|a related field))(?!\w)",
    re.IGNORECASE,
)
DEGREE_EXCEPTION_PATTERN = re.compile(r"a plus|nice to have", re.IGNORECASE)
ENROLLMENT_PATTERN = re.compile(
    r"\b(currently enrolled|must be enrolled|enrolled (in|at) an? (accredited )?"
    r"(college|university|degree)|pursuing an? .{0,40}?(degree|bachelor|master|ph\.?d)|"
    r"current (college |university |undergraduate |graduate )?students?|"
    r"rising (sophomore|junior|senior)s?|returning to school|class of 20\d\d|"
    r"expected graduation|graduation date)\b",
    re.IGNORECASE,
)
CLEARANCE_PATTERN = re.compile(
    r"\b(ts/sci|(active|current|secret|top secret|security|government|public trust)\s+clearance)\b",
    re.IGNORECASE,
)
NO_CLEARANCE_PATTERN = re.compile(
    r"\bno\s+(security\s+)?clearance\b|\bclearance\s+(is\s+)?not\s+required\b",
    re.IGNORECASE,
)
TAG_PATTERN = re.compile(r"<[^>]+>")
DEGREE_CONTEXT_BEFORE = 100
DEGREE_CONTEXT_AFTER = 150


def plain_text(raw: str) -> str:
    return html.unescape(TAG_PATTERN.sub(" ", raw or ""))


def requires_degree(job: JobData) -> bool:
    text = plain_text(job.description)
    for match in DEGREE_PATTERN.finditer(text):
        if not settings.ALLOW_DEGREE_A_PLUS:
            return True
        start = max(0, match.start() - DEGREE_CONTEXT_BEFORE)
        end = match.end() + DEGREE_CONTEXT_AFTER
        if not DEGREE_EXCEPTION_PATTERN.search(text[start:end]):
            return True
    return False


def requires_enrollment(job: JobData) -> bool:
    text = plain_text(f"{job.title} {job.description}")
    return bool(ENROLLMENT_PATTERN.search(text))


def requires_clearance(job: JobData) -> bool:
    text = plain_text(f"{job.title} {job.description}")
    return bool(CLEARANCE_PATTERN.search(text) and not NO_CLEARANCE_PATTERN.search(text))


def is_senior_only(text: str) -> bool:
    return bool(SENIOR_TITLE_PATTERN.search(text) and not JUNIOR_TITLE_PATTERN.search(text))


def is_internship(job: JobData) -> bool:
    text = f"{job.title} {job.employment_type} {job.seniority}"
    return bool(INTERNSHIP_PATTERN.search(text))


def is_developer_job(title: str) -> bool:
    if not DEVELOPER_TITLE_PATTERN.search(title):
        return False
    if NON_SOFTWARE_ENGINEERING_PATTERN.search(title) and not SOFTWARE_PATTERN.search(title):
        return False
    return True


def rejection_reason(job: JobData) -> str | None:
    if not job.is_remote:
        return "not remote"
    if not job.accepts_us:
        return "not open to US residents"
    if job.closed_at is not None:
        return "closed"
    if job.is_recruiting_agency:
        return "recruiting agency"

    company = job.company.lower()
    if any(blocked in company for blocked in BLOCKED_COMPANIES):
        return "blocked company"

    if not is_internship(job):
        return "not an internship"

    if is_senior_only(job.title):
        return "senior title"
    if is_senior_only(job.seniority):
        return "senior level"
    if INELIGIBLE_TITLE_PATTERN.search(job.title):
        return "not an eligible role"
    if not is_developer_job(job.title):
        return "not a developer job"

    if requires_degree(job):
        return "degree required"
    if requires_enrollment(job):
        return "student enrollment required"
    if requires_clearance(job):
        return "security clearance required"
    return None


def is_unpaid(job: JobData) -> bool:
    return bool(UNPAID_PATTERN.search(job.title) or UNPAID_PATTERN.search(job.description))
