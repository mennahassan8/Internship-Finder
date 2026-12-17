"""Central input validation/normalization helpers (Part 1).

Server-side authoritative. Returns (cleaned_value, error) or dict-of-errors
patterns used by models/controllers. Keep limits as named constants.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime
from urllib.parse import urlparse

# ---------- constants (tune here) ----------
ORG_NAME_MIN = 2
ORG_NAME_MAX = 100
ORG_DESC_MIN = 20
ORG_DESC_MAX = 1000
INDUSTRY_MIN = 2
INDUSTRY_MAX = 60
LOCATION_MIN = 2
LOCATION_MAX = 100
EMAIL_MAX = 120  # DB column is VARCHAR(120); prompt default 254 but keep DB-safe
PHONE_MIN_DIGITS = 7
PHONE_MAX_DIGITS = 15
WEBSITE_MAX = 255
CONTACT_NAME_MIN = 2
CONTACT_NAME_MAX = 60

TITLE_MIN = 3
TITLE_MAX = 100  # DB column is 150; use tighter safe limit
OPP_DESC_MIN = 30
OPP_DESC_MAX = 5000
OPP_LOCATION_MIN = 2
OPP_LOCATION_MAX = 100
SKILL_MIN = 1
SKILL_MAX_LEN = 40
SKILLS_MIN_COUNT = 1
SKILLS_MAX_COUNT = 15
ELIGIBILITY_MIN = 5
ELIGIBILITY_MAX = 500
APP_INSTRUCTIONS_MAX = 1000
MAX_DEADLINE_YEARS_AHEAD = 2

SIZE_OPTIONS = ("1-10", "11-50", "51-200", "201-500", "501-1000", "1000+")
# Existing repo values (kept for compatibility)
OPPORTUNITY_TYPES = ("internship", "full_time", "part_time", "training", "other")
REMOTE_OPTIONS = ("on_site", "remote", "hybrid")
REPORT_REASONS = (
    "suspicious_scam",
    "misleading_information",
    "inappropriate_content",
    "discriminatory",
    "other",
)

_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
# Letters: any unicode letter
_HAS_LETTER_RE = re.compile(r"[^\W\d_]", re.UNICODE)
# Org name: letters (unicode), digits, spaces, & . , ' - ( )
ORG_NAME_RE = re.compile(r"^[^\W_][\w\s&.,'()\-]*$", re.UNICODE)
# More explicit allowed set check for org name
ORG_NAME_ALLOWED_RE = re.compile(r"^[A-Za-z0-9\u00C0-\u024F\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\u1E00-\u1EFF\s&.,'()\-]+$")
# Location: letters, digits, spaces, , . - '
LOCATION_RE = re.compile(r"^[A-Za-z0-9\u00C0-\u024F\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\u1E00-\u1EFF\s,.\-']+$")
# Title: letters, digits, spaces, & . , + # / ( ) -
TITLE_RE = re.compile(r"^[A-Za-z0-9\u00C0-\u024F\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\u1E00-\u1EFF\s&.,+#/()\-]+$")
# Skill: letters, digits, spaces and + # . / -
SKILL_RE = re.compile(r"^[A-Za-z0-9\u00C0-\u024F\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\u1E00-\u1EFF\s+#./\-]+$")
# Contact person name: unicode letters, spaces, - ' .
PERSON_NAME_RE = re.compile(r"^[^\W\d_][^\W\d_ \-'.]*$", re.UNICODE)
# Email
EMAIL_RE = re.compile(r"^[A-Za-z0-9._+\-]+@([A-Za-z0-9\-]+\.)+[A-Za-z]{2,}$")
# Phone allowed chars
PHONE_ALLOWED_RE = re.compile(r"^\+?[\d\s().\-]+$")


def clean_text(value, *, collapse=True):
    """Normalize text input: stringify, strip, NFC, remove control chars, collapse spaces."""
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    # normalize newlines then remove dangerous control chars (keep \n, \t for long text handled separately)
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    value = unicodedata.normalize("NFC", value)
    value = _CONTROL_RE.sub("", value)
    value = value.strip()
    if collapse:
        # collapse whitespace (including newlines/tabs) to single spaces
        value = re.sub(r"\s+", " ", value)
    else:
        # for multiline: trim each line edge, collapse horizontal whitespace, limit blank lines
        lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in value.split("\n")]
        # collapse 3+ blank lines to 2
        cleaned = []
        blank_run = 0
        for ln in lines:
            if ln == "":
                blank_run += 1
                if blank_run <= 2:
                    cleaned.append(ln)
            else:
                blank_run = 0
                cleaned.append(ln)
        value = "\n".join(cleaned).strip()
    return value


def has_letter(value: str) -> bool:
    return bool(_HAS_LETTER_RE.search(value or ""))


def has_control_chars_raw(value) -> bool:
    if value is None:
        return False
    if not isinstance(value, str):
        value = str(value)
    return bool(_CONTROL_RE.search(value))


def is_digits_only(value: str) -> bool:
    s = (value or "").strip()
    return bool(s) and s.isdigit()


def _reject_scripty_single_line(value: str) -> str | None:
    # reject obvious script/tag injection in single-line fields
    if "<" in value or ">" in value:
        return "must not contain '<' or '>' characters."
    return None


def _contains_only_symbols_or_digits(value: str) -> bool:
    # true if there is no letter
    return not has_letter(value)


def normalize_email(value: str) -> str:
    return clean_text(value).lower()


def validate_email(value, *, required=True, field_label="Email"):
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{field_label} contains invalid characters."
    email = normalize_email(raw)
    if not email:
        if required:
            return "", f"{field_label} is required."
        return "", None
    if len(email) > EMAIL_MAX:
        return email, f"{field_label} must be at most {EMAIL_MAX} characters."
    if " " in email or ".." in email:
        return email, f"Enter a valid {field_label.lower()} (for example name@example.com)."
    if not EMAIL_RE.match(email):
        return email, f"Enter a valid {field_label.lower()} (for example name@example.com)."
    local, _, domain = email.partition("@")
    if not local or not domain:
        return email, f"Enter a valid {field_label.lower()} (for example name@example.com)."
    # local part must contain a letter and not be digits-only
    local_letters = re.sub(r"[0-9._+\-]", "", local)
    if not local_letters or local.isdigit():
        return email, f"{field_label} local part must include a letter and cannot be digits only."
    # domain labels sanity
    labels = domain.split(".")
    if any((not lab) or lab.startswith("-") or lab.endswith("-") or len(lab) > 63 for lab in labels):
        return email, f"Enter a valid {field_label.lower()} (for example name@example.com)."
    tld = labels[-1]
    if len(tld) < 2 or not tld.isalpha():
        return email, f"Enter a valid {field_label.lower()} with a valid domain (e.g. .com)."
    return email, None


def validate_phone(value, *, required=False, field_label="Contact phone"):
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{field_label} contains invalid characters."
    phone = clean_text(raw)
    if not phone:
        if required:
            return "", f"{field_label} is required."
        return "", None
    msg = _reject_scripty_single_line(phone)
    if msg:
        return phone, f"{field_label} {msg}"
    if not PHONE_ALLOWED_RE.match(phone):
        return phone, f"{field_label} may contain only digits, spaces, +, -, and parentheses."
    digits = re.sub(r"\D", "", phone)
    if len(digits) < PHONE_MIN_DIGITS or len(digits) > PHONE_MAX_DIGITS:
        return phone, f"{field_label} must contain {PHONE_MIN_DIGITS} to {PHONE_MAX_DIGITS} digits."
    # normalize: collapse spaces (already), keep leading + if present
    return phone, None


def validate_url(value, *, required=False, field_label="Website"):
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{field_label} contains invalid characters."
    url = clean_text(raw)
    if not url:
        if required:
            return "", f"{field_label} is required."
        return "", None
    msg = _reject_scripty_single_line(url)
    if msg:
        return url, f"{field_label} {msg}"
    if len(url) > WEBSITE_MAX:
        return url, f"{field_label} must be at most {WEBSITE_MAX} characters."
    if " " in url:
        return url, f"{field_label} must be a valid URL (for example https://example.com)."
    parsed = urlparse(url)
    scheme = (parsed.scheme or "").lower()
    if scheme not in ("http", "https"):
        return url, f"{field_label} must be a valid URL starting with http:// or https://."
    host = (parsed.hostname or "")
    if not host or "." not in host or host.startswith(".") or host.endswith("."):
        return url, f"{field_label} must include a valid host name (for example https://example.com)."
    if not re.match(r"^[A-Za-z0-9.\-]+$", host):
        return url, f"{field_label} host contains invalid characters."
    return url, None
def validate_org_name(value, *, required=True):
    label = "Organization name"
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{label} contains invalid characters."
    name = clean_text(raw)
    if not name:
        return "", f"{label} is required." if required else None
    msg = _reject_scripty_single_line(name)
    if msg:
        return name, f"{label} {msg}"
    if len(name) < ORG_NAME_MIN or len(name) > ORG_NAME_MAX:
        return name, f"{label} must be between {ORG_NAME_MIN} and {ORG_NAME_MAX} characters."
    if not has_letter(name):
        return name, f"{label} must contain at least one letter."
    if not ORG_NAME_ALLOWED_RE.match(name):
        return name, f"{label} may contain letters, numbers, spaces, and & . , ' - ( )."
    return name, None


def validate_person_name(value, *, required=True, field_label="Name"):
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{field_label} contains invalid characters."
    name = clean_text(raw)
    if not name:
        return "", f"{field_label} is required." if required else None
    msg = _reject_scripty_single_line(name)
    if msg:
        return name, f"{field_label} {msg}"
    if len(name) < CONTACT_NAME_MIN or len(name) > CONTACT_NAME_MAX:
        return name, f"{field_label} must be between {CONTACT_NAME_MIN} and {CONTACT_NAME_MAX} characters."
    # letters, spaces, hyphen, apostrophe, dot
    if not re.match(r"^[A-Za-z\u00C0-\u024F\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\u1E00-\u1EFF\s'.\-]+$", name):
        return name, f"{field_label} may contain letters, spaces, hyphens, apostrophes, and periods only."
    if not has_letter(name):
        return name, f"{field_label} must contain at least one letter."
    return name, None


def validate_long_text(value, *, required=True, min_len=1, max_len=5000, field_label="Field"):
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    # allow newlines in long text
    if has_control_chars_raw(raw):
        return "", f"{field_label} contains invalid characters."
    text = clean_text(raw, collapse=False)
    if not text:
        if required:
            return "", f"{field_label} is required."
        return "", None
    # reject script-y tags
    if "<" in text or ">" in text:
        return text, f"{field_label} must be plain text and must not contain '<' or '>'."
    if len(text) < min_len or len(text) > max_len:
        if required:
            return text, f"{field_label} must be between {min_len} and {max_len} characters."
        return text, f"{field_label} must be at most {max_len} characters."
    if not has_letter(text):
        return text, f"{field_label} must contain meaningful text (include at least one letter)."
    # reject repeated single character noise like "aaaaaaa"
    compact = re.sub(r"\s+", "", text)
    if len(compact) >= 5 and len(set(compact.lower())) == 1:
        return text, f"{field_label} must contain meaningful text."
    return text, None


def validate_industry(value, *, required=True):
    label = "Industry"
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{label} contains invalid characters."
    ind = clean_text(raw)
    if not ind:
        return "", f"{label} is required." if required else None
    msg = _reject_scripty_single_line(ind)
    if msg:
        return ind, f"{label} {msg}"
    if len(ind) < INDUSTRY_MIN or len(ind) > INDUSTRY_MAX:
        return ind, f"{label} must be between {INDUSTRY_MIN} and {INDUSTRY_MAX} characters."
    if not has_letter(ind):
        return ind, f"{label} must contain at least one letter."
    if not re.match(r"^[A-Za-z\u00C0-\u024F\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\u1E00-\u1EFF\s&\-/]+$", ind):
        return ind, f"{label} may contain letters, spaces, &, -, and /."
    return ind, None


def validate_location(value, *, required=True, field_label="Location"):
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{field_label} contains invalid characters."
    loc = clean_text(raw)
    if not loc:
        return "", f"{field_label} is required." if required else None
    msg = _reject_scripty_single_line(loc)
    if msg:
        return loc, f"{field_label} {msg}"
    min_len = LOCATION_MIN if required else 2
    if len(loc) < min_len or len(loc) > LOCATION_MAX:
        return loc, f"{field_label} must be between {min_len} and {LOCATION_MAX} characters."
    if not has_letter(loc):
        return loc, f"{field_label} must contain at least one letter."
    if not LOCATION_RE.match(loc):
        return loc, f"{field_label} may contain letters, numbers, spaces, commas, periods, hyphens, and apostrophes."
    return loc, None


def validate_org_size(value, *, allowed_sizes=SIZE_OPTIONS):
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", "Organization size contains invalid characters."
    size = clean_text(raw)
    if not size:
        return "", None
    if size not in allowed_sizes:
        return size, "Select a valid organization size."
    return size, None


def validate_title(value, *, required=True):
    label = "Title"
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{label} contains invalid characters."
    title = clean_text(raw)
    if not title:
        return "", f"{label} is required." if required else None
    msg = _reject_scripty_single_line(title)
    if msg:
        return title, f"{label} {msg}"
    if len(title) < TITLE_MIN or len(title) > TITLE_MAX:
        return title, f"{label} must be between {TITLE_MIN} and {TITLE_MAX} characters and contain at least one letter."
    if not has_letter(title):
        return title, f"{label} must be between {TITLE_MIN} and {TITLE_MAX} characters and contain at least one letter."
    if not TITLE_RE.match(title):
        return title, f"{label} may contain letters, numbers, spaces, and & . , + # / ( ) -."
    return title, None


def validate_enum(value, *, allowed, field_label, required=False):
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{field_label} contains invalid characters."
    val = clean_text(raw)
    if not val:
        return "", f"{field_label} is required." if required else None
    if val not in allowed:
        return val, f"Choose a valid {field_label.lower()}."
    return val, None
def parse_iso_date(value, *, field_label="Deadline"):
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return None, "", f"{field_label} contains invalid characters."
    text = clean_text(raw)
    if not text:
        return None, "", None
    # strict ISO YYYY-MM-DD
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", text):
        return None, text, f"{field_label} must be a valid date (YYYY-MM-DD)."
    try:
        parsed = datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return None, text, f"{field_label} must be a real calendar date."
    return parsed, text, None


def validate_deadline(value, *, required=False, must_be_future=False, not_past=False):
    label = "Deadline"
    parsed, text, err = parse_iso_date(value, field_label=label)
    if err:
        return None, text, err
    if parsed is None:
        if required:
            return None, "", f"{label} is required."
        return None, "", None
    today = date.today()
    if must_be_future and parsed <= today:
        return parsed, text, f"{label} must be in the future."
    if not_past and parsed < today:
        return parsed, text, f"{label} must not be in the past."
    max_date = today.replace(year=today.year + MAX_DEADLINE_YEARS_AHEAD)
    if parsed > max_date:
        return parsed, text, f"{label} must be within {MAX_DEADLINE_YEARS_AHEAD} years from today."
    return parsed, text, None


def validate_skills(value, *, required=False):
    label = "Required skills"
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{label} contains invalid characters."
    text = clean_text(raw)
    if not text:
        if required:
            return "", f"{label} are required to publish (provide at least one skill)."
        return "", None
    # reject empty items like ",," or trailing commas creating empties
    parts_raw = text.split(",")
    items = []
    seen = set()
    for part in parts_raw:
        item = clean_text(part)
        if not item:
            return text, f"{label} contain an empty item. Remove extra commas."
        if len(item) < SKILL_MIN or len(item) > SKILL_MAX_LEN:
            return text, f"Each skill must be between {SKILL_MIN} and {SKILL_MAX_LEN} characters."
        if not has_letter(item) and not re.search(r"[A-Za-z0-9]", item):
            return text, "Each skill must contain letters or numbers."
        if not SKILL_RE.match(item):
            return text, "Skills may contain letters, numbers, spaces, and + # . / - (for example C++, C#, .NET, CI/CD)."
        key = item.casefold()
        if key in seen:
            continue
        seen.add(key)
        items.append(item)
    if len(items) < SKILLS_MIN_COUNT:
        return text, f"Provide at least {SKILLS_MIN_COUNT} skill."
    if len(items) > SKILLS_MAX_COUNT:
        return text, f"Provide no more than {SKILLS_MAX_COUNT} skills."
    normalized = ", ".join(items)
    return normalized, None


def _pick(data, key):
    # supports dict-like or FormData; missing -> ""
    if data is None:
        return ""
    try:
        return data.get(key, "")
    except Exception:
        return ""


def validate_organization_profile(data):
    """Validate/clean employer org profile. Returns (cleaned_dict, errors)."""
    cleaned = {}
    errors = {}

    name, err = validate_org_name(_pick(data, "organization_name"), required=True)
    cleaned["organization_name"] = name
    if err: errors["organization_name"] = err

    desc, err = validate_long_text(_pick(data, "description"), required=True,
                                   min_len=ORG_DESC_MIN, max_len=ORG_DESC_MAX,
                                   field_label="Description")
    cleaned["description"] = desc
    if err: errors["description"] = err

    industry, err = validate_industry(_pick(data, "industry"), required=True)
    cleaned["industry"] = industry
    if err: errors["industry"] = err

    location, err = validate_location(_pick(data, "location"), required=True, field_label="Location")
    cleaned["location"] = location
    if err: errors["location"] = err

    email, err = validate_email(_pick(data, "contact_email"), required=True, field_label="Contact email")
    cleaned["contact_email"] = email
    if err: errors["contact_email"] = err

    phone, err = validate_phone(_pick(data, "contact_phone"), required=False, field_label="Contact phone")
    cleaned["contact_phone"] = phone
    if err: errors["contact_phone"] = err

    website, err = validate_url(_pick(data, "website"), required=False, field_label="Website")
    cleaned["website"] = website
    if err: errors["website"] = err

    size, err = validate_org_size(_pick(data, "organization_size"), allowed_sizes=SIZE_OPTIONS)
    cleaned["organization_size"] = size
    if err: errors["organization_size"] = err

    # optional contact person name (not currently in form/model) - validate only if present/non-empty
    contact_person_raw = _pick(data, "contact_person_name")
    if clean_text(contact_person_raw):
        cp, err = validate_person_name(contact_person_raw, required=True, field_label="Contact person name")
        cleaned["contact_person_name"] = cp
        if err: errors["contact_person_name"] = err

    return cleaned, errors


def validate_opportunity(data, *, require_publish_fields=False, require_future_deadline=False):
    """Validate/clean opportunity. Returns (cleaned_dict, errors).

    mode behavior:
    - draft (default): only title required.
    - publish (require_publish_fields=True): all publish-required fields required.
    """
    cleaned = {}
    errors = {}

    title, err = validate_title(_pick(data, "title"), required=True)
    cleaned["title"] = title
    if err: errors["title"] = err

    desc_required = require_publish_fields
    desc, err = validate_long_text(_pick(data, "description"), required=desc_required,
                                   min_len=OPP_DESC_MIN, max_len=OPP_DESC_MAX,
                                   field_label="Description")
    if err == "Description is required." and require_publish_fields:
        err = "Description is required to publish." 
    cleaned["description"] = desc
    if err: errors["description"] = err

    job_type, err = validate_enum(_pick(data, "type"), allowed=OPPORTUNITY_TYPES,
                                  field_label="Opportunity type", required=require_publish_fields)
    if err == "Opportunity type is required." and require_publish_fields:
        err = "Opportunity type is required to publish." 
    cleaned["type"] = job_type
    if err: errors["type"] = err

    remote, err = validate_enum(_pick(data, "remote_status"), allowed=REMOTE_OPTIONS,
                                field_label="Work arrangement", required=require_publish_fields)
    if err == "Work arrangement is required." and require_publish_fields:
        err = "Work arrangement is required to publish." 
    cleaned["remote_status"] = remote
    if err: errors["remote_status"] = err

    location_required = require_publish_fields and remote != "remote"
    location, err = validate_location(_pick(data, "location"), required=location_required,
                                      field_label="Location")
    if err == "Location is required." and require_publish_fields and location_required:
        err = "Location is required unless the role is remote."
    cleaned["location"] = location
    if err: errors["location"] = err

    skills_required = require_publish_fields
    skills, err = validate_skills(_pick(data, "required_skills"), required=skills_required)
    if err == "Required skills are required to publish (provide at least one skill)." and require_publish_fields:
        pass
    cleaned["required_skills"] = skills
    if err: errors["required_skills"] = err

    elig_required = require_publish_fields
    eligibility, err = validate_long_text(_pick(data, "eligibility"), required=elig_required,
                                          min_len=ELIGIBILITY_MIN, max_len=ELIGIBILITY_MAX,
                                          field_label="Eligibility")
    if err == "Eligibility is required." and require_publish_fields:
        err = "Eligibility is required to publish." 
    cleaned["eligibility"] = eligibility
    if err: errors["eligibility"] = err

    instr_required = False  # optional per prompt even on publish
    instructions, err = validate_long_text(_pick(data, "application_instructions"), required=instr_required,
                                           min_len=5, max_len=APP_INSTRUCTIONS_MAX,
                                           field_label="Application instructions")
    # if empty and optional, clear
    if not clean_text(_pick(data, "application_instructions")):
        instructions, err = "", None
    cleaned["application_instructions"] = instructions
    if err: errors["application_instructions"] = err

    # deadline: required on publish, optional on draft; on create/edit (not_past) and publish (future)
    deadline_required = require_publish_fields
    parsed_deadline, deadline_text, err = validate_deadline(
        _pick(data, "deadline"),
        required=deadline_required,
        must_be_future=require_future_deadline,
        not_past=(not require_future_deadline),
    )
    # store as ISO string or "" (models expect string/None)
    cleaned["deadline"] = deadline_text
    if err:
        errors["deadline"] = err
    # extra: if present on draft but in past (editing) - we treat as not_past when caller sets require_future_deadline? 
    # Caller for edit passes require_future_deadline=True when publish/complete; for draft saves we still disallow past.
    # So enforce not_past whenever a deadline is provided.
    if not err and parsed_deadline is not None and parsed_deadline < date.today():
        errors["deadline"] = "Deadline must not be in the past."

    return cleaned, errors
