"""Central input validation/normalization helpers.

Server-side authoritative. Validators return ``(cleaned_value, error)`` or
``(cleaned_dict, errors)``. Limits, option lists and word lists live in
``src/app/utils/constants.py``; the names are re-exported here so existing
imports keep working.
"""
from __future__ import annotations

import ipaddress
import re
import unicodedata
from datetime import date, datetime
from urllib.parse import urlparse

from .constants import (
    ADMIN_NOTE_MAX, ALL_SKILLS, APP_INSTRUCTIONS_MAX, APP_INSTRUCTIONS_MIN,
    APP_INSTRUCTIONS_MIN_WORDS, CITY_MAX, CITY_MIN, COMMON_PASSWORDS,
    CONTACT_NAME_MAX, CONTACT_NAME_MIN, CONTACT_PHONE_FIELD_MAX, COUNTRIES,
    DOMAIN_LABEL_MAX, EMAIL_MAX, ELIGIBILITY_MAX, ELIGIBILITY_MIN,
    ELIGIBILITY_OPTIONS, FULL_NAME_MAX, FULL_NAME_MIN,
    INDUSTRY_KEYWORDS, INDUSTRY_MAX, INDUSTRY_MIN, INDUSTRY_OTHER,
    INDUSTRY_OPTIONS, LOCATION_MAX, LOCATION_MIN, MAX_DEADLINE_YEARS_AHEAD,
    MEANINGFUL_MAX_AVG_WORD_LENGTH, MEANINGFUL_MAX_NO_VOWEL_RATIO,
    MEANINGFUL_MAX_WORD_LENGTH, MEANINGFUL_MIN_AVG_WORD_LENGTH,
    MEANINGFUL_MIN_COMMON_RATIO, MEANINGFUL_MIN_LETTER_RATIO,
    MEANINGFUL_MIN_ORG_CONTEXT_MATCHES, MEANINGFUL_MIN_UNIQUE_RATIO,
    MEANINGFUL_REPEAT_RUN_LIMIT, OPP_DESC_MAX, OPP_DESC_MIN, OPP_DESC_MIN_WORDS,
    OPP_LOCATION_MAX, OPP_LOCATION_MIN, OPPORTUNITY_TYPES, ORG_DESC_MAX,
    ORG_DESC_MIN, ORG_DESC_MIN_WORDS, ORG_NAME_MAX, ORG_NAME_MIN,
    ORG_SIZE_FIELD_MAX, ORG_TYPE_FIELD_MAX, ORGANIZATION_TYPES,
    ORG_CONTEXT_WORDS, PASSWORD_MAX, PASSWORD_MIN, PASSWORD_SPECIAL_CHARS,
    PERSONAL_TOKEN_MIN_LENGTH, PHONE_MAX_DIGITS, PHONE_MIN_DIGITS,
    REMOTE_OPTIONS, REPORT_DESC_MAX, REPORT_DESC_MIN, REPORT_DESC_MIN_WORDS,
    REPORT_REASONS, ROLE_CONTEXT_WORDS, SIZE_OPTIONS,
    SKILL_EARLY_GUARD_EXTRA, SKILL_MAX_LEN, SKILL_MIN, SKILLS_BY_CATEGORY,
    SKILLS_MAX_COUNT, SKILLS_MIN_COUNT, STOP_WORDS, TITLE_MAX, TITLE_MIN,
    TLD_MIN_LENGTH, WEBSITE_MAX,
    EMAIL_DOMAIN_LABELS_MAX, EMAIL_DOMAIN_NAME_MIN, EMAIL_LOCAL_MAX, EMAIL_TLD_MAX,
    ABOUT_MAX, ABOUT_MIN, ABOUT_MIN_WORDS, ADMIN_NOTE_MAX, GRAD_YEAR_YEARS_AHEAD,
    GRAD_YEAR_YEARS_BACK, INSTITUTION_MAX, INSTITUTION_MIN, INTERESTS_MAX,
    INTERESTS_MIN, SEARCH_QUERY_MAX, STUDENT_SKILLS_MAX_COUNT,
)

# ---------- regexes ----------
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_HAS_LETTER_RE = re.compile(r"[^\W\d_]", re.UNICODE)
ORG_NAME_ALLOWED_RE = re.compile(
    r"^[A-Za-z0-9\u00C0-\u024F\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\u1E00-\u1EFF\s&.,'()\-]+$"
)
FULL_NAME_RE = re.compile(
    r"^[A-Za-z\u00C0-\u024F\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\u1E00-\u1EFF\s'.\-]+$"
)
CITY_RE = re.compile(
    r"^[A-Za-z\u00C0-\u024F\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\u1E00-\u1EFF\s'.\-]+$"
)
LOCATION_RE = re.compile(
    r"^[A-Za-z0-9\u00C0-\u024F\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\u1E00-\u1EFF\s,.\-']+$"
)
TITLE_RE = re.compile(
    r"^[A-Za-z0-9\u00C0-\u024F\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\u1E00-\u1EFF\s&.,+#/()\-]+$"
)
SKILL_RE = re.compile(
    r"^[A-Za-z0-9\u00C0-\u024F\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\u1E00-\u1EFF\s+#./\-]+$"
)
CUSTOM_INDUSTRY_RE = re.compile(
    r"^[A-Za-z\u00C0-\u024F\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\u1E00-\u1EFF\s&,\-]+$"
)
EMAIL_RE = re.compile(r"^[A-Za-z0-9._+\-]+@([A-Za-z0-9\-]+\.)+[A-Za-z]{2,}$")
PHONE_ALLOWED_RE = re.compile(r"^\+?[\d\s().\-]+$")
BARE_DOMAIN_RE = re.compile(r"^(?:www\.)?[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$")
LETTER_WORD_RE = re.compile(r"[^\W\d_]+", re.UNICODE)
REPEATED_CHAR_RE = re.compile(r"(.)\1{" + str(MEANINGFUL_REPEAT_RUN_LIMIT) + r",}", re.IGNORECASE)
ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]")
VOWEL_RE = re.compile(r"[aeiouy]", re.IGNORECASE)


# ---------- generic helpers ----------
def clean_text(value, *, collapse=True):
    """Stringify, NFC-normalize, strip control chars, trim and collapse spaces."""
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    value = unicodedata.normalize("NFC", value)
    value = _CONTROL_RE.sub("", value)
    value = value.strip()
    if collapse:
        return re.sub(r"\s+", " ", value)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in value.split("\n")]
    cleaned = []
    blank_run = 0
    for line in lines:
        if line == "":
            blank_run += 1
            if blank_run <= 2:
                cleaned.append(line)
        else:
            blank_run = 0
            cleaned.append(line)
    return "\n".join(cleaned).strip()


def has_letter(value: str) -> bool:
    return bool(_HAS_LETTER_RE.search(value or ""))


def letter_count(value: str) -> int:
    return len(_HAS_LETTER_RE.findall(value or ""))


def digit_count(value: str) -> int:
    return sum(1 for ch in (value or "") if ch.isdigit())


def has_control_chars_raw(value) -> bool:
    if value is None:
        return False
    if not isinstance(value, str):
        value = str(value)
    return bool(_CONTROL_RE.search(value))


def is_digits_only(value: str) -> bool:
    text = (value or "").strip()
    return bool(text) and text.isdigit()


def _reject_scripty_single_line(value: str) -> str | None:
    if "<" in value or ">" in value:
        return "must not contain '<' or '>' characters."
    return None


def _is_repeated_noise(value: str) -> bool:
    letters = "".join(_HAS_LETTER_RE.findall(value or "")).casefold()
    return len(letters) >= 6 and len(set(letters)) <= 1


def _light_title(value: str) -> str:
    """Title-case only uniformly cased input; keep mixed case (CI/CD) intact."""
    if not value:
        return value
    return value.title() if value.islower() or value.isupper() else value


def _letter_words(text: str) -> list[str]:
    return LETTER_WORD_RE.findall(text or "")


def _stem(word: str) -> str:
    word = word.casefold()
    if len(word) > 5 and word.endswith("ies"):
        return word[:-3] + "y"
    for suffix in ("ations", "ation", "ments", "ment", "ness", "ings", "ing", "ers", "er", "es", "s"):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            return word[:-len(suffix)]
    return word


def _term_matches(word: str, term: str) -> bool:
    w, t = _stem(word), _stem(term)
    if not w or not t:
        return False
    if w == t:
        return True
    if len(w) >= 4 and len(t) >= 4:
        return w.startswith(t[:4]) or t.startswith(w[:4])
    return False


def normalize_email(value: str) -> str:
    return clean_text(value).lower()


def _pick(data, key):
    if data is None:
        return ""
    try:
        return data.get(key, "")
    except Exception:
        return ""


# ---------- registration fields ----------
def validate_full_name(value, *, required=True):
    label = "Full name"
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{label} contains invalid characters."
    name = clean_text(raw)
    if not name:
        return "", f"{label} is required." if required else None
    if len(name) < FULL_NAME_MIN:
        return name, f"{label} must be at least {FULL_NAME_MIN} characters."
    if len(name) > FULL_NAME_MAX:
        return name, f"{label} must be at most {FULL_NAME_MAX} characters."
    if not FULL_NAME_RE.match(name):
        return name, f"{label} can contain letters only (no numbers)."
    if letter_count(name) < 2:
        return name, f"{label} must contain at least 2 letters."
    if _is_repeated_noise(name):
        return name, f"{label} must contain real letters, not repeated characters."
    return name, None


def validate_email(value, *, required=True, field_label="Email"):
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{field_label} contains invalid characters."
    email = normalize_email(raw)
    if not email:
        return "", f"{field_label} is required." if required else None
    if len(email) > EMAIL_MAX:
        return email, f"{field_label} must be at most {EMAIL_MAX} characters."
    if " " in email or ".." in email:
        return email, f"Enter a valid {field_label.lower()} (for example name@example.com)."
    if not EMAIL_RE.match(email):
        return email, f"Enter a valid {field_label.lower()} (for example name@example.com)."
    local, _, domain = email.partition("@")
    if not local or local.startswith(".") or local.endswith("."):
        return email, f"Enter a valid {field_label.lower()} (for example name@example.com)."
    if not re.sub(r"[0-9._+\-]", "", local):
        return email, f"{field_label} must include letters before the @ (numbers alone are not allowed)."
    if not local[0].isalpha():
        return email, f"{field_label} must start with a letter (for example sara.ali@gmail.com)."
    if len(local) > EMAIL_LOCAL_MAX:
        return email, f"The part before the @ can be at most {EMAIL_LOCAL_MAX} characters."
    if re.search(r"[._+\-]{2,}", local) or not local[-1].isalnum():
        return email, f"{field_label} can't have two symbols in a row or end with a symbol before the @."
    labels = domain.split(".")
    if any((not lab) or lab.startswith("-") or lab.endswith("-") or len(lab) > DOMAIN_LABEL_MAX for lab in labels):
        return email, f"Enter a valid {field_label.lower()} (for example name@example.com)."
    if len(labels[-1]) < TLD_MIN_LENGTH or not labels[-1].isalpha():
        return email, f"Enter a valid {field_label.lower()} with a valid domain (e.g. .com)."
    if len(labels[-1]) > EMAIL_TLD_MAX or len(labels) > EMAIL_DOMAIN_LABELS_MAX:
        return email, f"Enter a valid {field_label.lower()} with a valid domain (e.g. .com)."
    if not labels[0][0].isalpha() or len(labels[0]) < EMAIL_DOMAIN_NAME_MIN:
        return email, (f"After the @ use a real provider or organization name "
                       f"(for example gmail.com, company.com or university.edu.eg).")
    return email, None


def validate_new_password(password, *, email="", full_name=""):
    """Return an error describing every missing strength requirement, or None."""
    if password is None:
        password = ""
    if not isinstance(password, str):
        password = str(password)
    missing = []
    if not password:
        return "Password is required."
    if len(password) < PASSWORD_MIN or len(password) > PASSWORD_MAX:
        missing.append(f"Password must be between {PASSWORD_MIN} and {PASSWORD_MAX} characters.")
    if any(ch.isspace() for ch in password):
        missing.append("Password must not contain spaces.")
    if not any(ch.isupper() for ch in password):
        missing.append("Password needs an uppercase letter.")
    if not any(ch.islower() for ch in password):
        missing.append("Password needs a lowercase letter.")
    if not any(ch.isdigit() for ch in password):
        missing.append("Password needs a digit.")
    if not any(ch in PASSWORD_SPECIAL_CHARS for ch in password):
        missing.append("Password needs a special character.")
    local = (email or "").partition("@")[0].casefold()
    name = (full_name or "").casefold()
    name_parts = [part for part in re.split(r"[\s'.\-]+", name)
                  if len(part) >= PERSONAL_TOKEN_MIN_LENGTH]
    blocked_names = (
        ([local] if len(local) >= PERSONAL_TOKEN_MIN_LENGTH else [])
        + ([name] if len(name) >= PERSONAL_TOKEN_MIN_LENGTH else [])
        + name_parts
    )
    if any(part and part in password.casefold() for part in blocked_names):
        missing.append("Password must not contain your email name or full name.")
    normalized = re.sub(r"[^A-Za-z0-9]", "", password).casefold()
    if normalized in COMMON_PASSWORDS:
        missing.append("Password is too common; choose a stronger password.")
    return "; ".join(missing) if missing else None


# ---------- employer profile fields ----------
def validate_phone(value, *, required=False, field_label="Contact phone"):
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{field_label} contains invalid characters."
    phone = clean_text(raw)
    if not phone:
        return "", f"{field_label} is required." if required else None
    msg = _reject_scripty_single_line(phone)
    if msg:
        return phone, f"{field_label} {msg}"
    if not PHONE_ALLOWED_RE.match(phone):
        return phone, f"{field_label} may contain only digits, spaces, +, -, and parentheses."
    digits = re.sub(r"\D", "", phone)
    if len(digits) < PHONE_MIN_DIGITS or len(digits) > PHONE_MAX_DIGITS:
        return phone, f"{field_label} must contain between {PHONE_MIN_DIGITS} and {PHONE_MAX_DIGITS} digits."
    return phone, None


def validate_url(value, *, required=False, field_label="Website"):
    """Validate/normalize a website; bare domains get https:// prepended."""
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{field_label} contains invalid characters."
    url = clean_text(raw)
    if not url:
        return "", f"{field_label} is required." if required else None
    if "<" in url or ">" in url or "\\" in url:
        return url, f"Enter a valid {field_label.lower()} such as https://www.example.com"
    if " " in url:
        return url, f"Enter a valid {field_label.lower()} such as https://www.example.com"
    if "://" not in url and BARE_DOMAIN_RE.match(url.split("/", 1)[0]):
        url = "https://" + url
    if len(url) > WEBSITE_MAX:
        return url, f"{field_label} must be at most {WEBSITE_MAX} characters."
    parsed = urlparse(url)
    scheme = (parsed.scheme or "").lower()
    if scheme not in ("http", "https"):
        return url, f"Enter a valid {field_label.lower()} such as https://www.example.com"
    if parsed.username or parsed.password:
        return url, f"{field_label} can't include a username or password."
    host = (parsed.hostname or "").lower()
    if not host:
        return url, f"Enter a valid {field_label.lower()} such as https://www.example.com"
    if host in ("localhost",) or "." not in host or host.startswith(".") or host.endswith(".") or ".." in host:
        return url, f"Enter a valid {field_label.lower()} such as https://www.example.com"
    try:
        ipaddress.ip_address(host)
        return url, f"Enter a valid {field_label.lower()} such as https://www.example.com"
    except ValueError:
        pass
    if not has_letter(host):
        return url, f"Enter a valid {field_label.lower()} such as https://www.example.com"
    labels = host.split(".")
    if any((not lab) or lab.startswith("-") or lab.endswith("-") or len(lab) > DOMAIN_LABEL_MAX for lab in labels):
        return url, f"Enter a valid {field_label.lower()} such as https://www.example.com"
    tld = labels[-1]
    if len(tld) < TLD_MIN_LENGTH or not tld.isalpha():
        return url, f"Enter a valid {field_label.lower()} such as https://www.example.com"
    netloc_tail = parsed.netloc.split("@")[-1]
    if ":" in netloc_tail:
        return url, f"Enter a valid {field_label.lower()} such as https://www.example.com"
    path = parsed.path or ""
    query = parsed.query or ""
    if "<" in path or ">" in path or "<" in query or ">" in query:
        return url, f"Enter a valid {field_label.lower()} such as https://www.example.com"
    path = path.rstrip("/")
    normalized = f"{scheme}://{host}{path}" + (f"?{query}" if query else "")
    return normalized, None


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
    if not ORG_NAME_ALLOWED_RE.match(name):
        return name, f"{label} may contain letters, numbers, spaces, and & . , ' - ( )."
    if letter_count(name) < 2 or digit_count(name) >= letter_count(name):
        return name, f"{label} must contain more letters than numbers."
    if _is_repeated_noise(name):
        return name, f"{label} must contain meaningful text, not repeated characters."
    return name, None


def validate_person_name(value, *, required=True, field_label="Contact person name"):
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{field_label} contains invalid characters."
    name = clean_text(raw)
    if not name:
        return "", f"{field_label} is required." if required else None
    if len(name) < CONTACT_NAME_MIN or len(name) > CONTACT_NAME_MAX:
        return name, f"{field_label} must be between {CONTACT_NAME_MIN} and {CONTACT_NAME_MAX} characters."
    if not re.match(r"^[A-Za-z\u00C0-\u024F\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\u1E00-\u1EFF\s'.\-]+$", name):
        return name, f"{field_label} may contain letters, spaces, hyphens, apostrophes, and periods only."
    if letter_count(name) < 2:
        return name, f"{field_label} must contain at least 2 letters."
    return name, None


def validate_long_text(value, *, required=True, min_len=1, max_len=5000, field_label="Field"):
    """Plain-text length validation with unambiguous min/max messages."""
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{field_label} contains invalid characters."
    text = clean_text(raw, collapse=False)
    if not text:
        return "", f"{field_label} is required." if required else None
    if "<" in text or ">" in text:
        return text, f"{field_label} must be plain text and must not contain '<' or '>'."
    if len(text) < min_len:
        return text, f"{field_label} must be at least {min_len} characters."
    if len(text) > max_len:
        return text, f"{field_label} must be at most {max_len} characters."
    if not has_letter(text):
        return text, f"{field_label} must contain meaningful text (include at least one letter)."
    if _is_repeated_noise(text):
        return text, f"{field_label} must contain meaningful text, not repeated characters."
    return text, None


def validate_meaningful_text(text, *, min_chars, max_chars, min_words, label="Description",
                             required=True, context_terms=None, industry=None,
                             org_name=None, role_title=None, skills=None,
                             require_relevance=False, kind="general"):
    """Deterministic offline heuristic that blocks junk and off-topic filler.

    Layered checks: normalize + limits -> letters dominate -> keyboard-mash
    patterns -> unique/common-word checks -> optional relevance to context.
    This is a quality filter, not a semantic AI check.
    """
    raw = text if isinstance(text, str) else ("" if text is None else str(text))
    if has_control_chars_raw(raw):
        return "", f"{label} contains invalid characters."
    cleaned = clean_text(raw, collapse=False)
    if not cleaned:
        return "", f"{label} is required." if required else None
    if "<" in cleaned or ">" in cleaned:
        return cleaned, f"{label} must be plain text and must not contain '<' or '>'."
    if len(cleaned) < min_chars:
        return cleaned, f"{label} must be at least {min_chars} characters."
    if len(cleaned) > max_chars:
        return cleaned, f"{label} must be at most {max_chars} characters."
    words = _letter_words(cleaned)
    if len(words) < min_words:
        return cleaned, f"{label} needs at least {min_words} words (write a few real sentences)."
    junk = f"{label} looks like random characters; write a few real sentences."
    letters = sum(1 for ch in cleaned if ch.isalpha())
    nonspace = sum(1 for ch in cleaned if not ch.isspace())
    if nonspace and letters / nonspace < MEANINGFUL_MIN_LETTER_RATIO:
        return cleaned, junk
    if any(len(word) > MEANINGFUL_MAX_WORD_LENGTH for word in words):
        return cleaned, junk
    if REPEATED_CHAR_RE.search(re.sub(r"\s+", "", cleaned)):
        return cleaned, junk
    uses_arabic = bool(ARABIC_RE.search(cleaned))
    if not uses_arabic:
        no_vowel = [w for w in words if not VOWEL_RE.search(w)]
        if len(no_vowel) / len(words) > MEANINGFUL_MAX_NO_VOWEL_RATIO:
            return cleaned, junk
        avg_len = sum(len(w) for w in words) / len(words)
        if not (MEANINGFUL_MIN_AVG_WORD_LENGTH <= avg_len <= MEANINGFUL_MAX_AVG_WORD_LENGTH):
            return cleaned, junk
    unique_ratio = len({w.casefold() for w in words}) / len(words)
    if unique_ratio < MEANINGFUL_MIN_UNIQUE_RATIO:
        return cleaned, junk
    if not uses_arabic:
        common_count = sum(1 for w in words if w.casefold() in STOP_WORDS)
        clear_structure = (
            cleaned.rstrip().endswith((".", "!", "?"))
            or (cleaned.count(",") >= 2 and len(words) >= 8)
        )
        if common_count / len(words) < MEANINGFUL_MIN_COMMON_RATIO and not clear_structure:
            return cleaned, f"{label} needs a few real sentences describing the work involved."

    if require_relevance:
        terms = {term for term in (context_terms or []) if term}
        if industry:
            terms.update(re.split(r"[^\w\u00C0-\u024F\u0600-\u06FF]+", industry, flags=re.UNICODE))
            terms.update(INDUSTRY_KEYWORDS.get(industry, ()))
            for other_industry, keywords in INDUSTRY_KEYWORDS.items():
                if other_industry.casefold() == str(industry).casefold():
                    terms.update(keywords)
                    break
        if org_name:
            terms.update(_letter_words(org_name))
        if role_title:
            terms.update(_letter_words(role_title))
        if skills:
            if isinstance(skills, str):
                terms.update(_letter_words(skills))
            else:
                for skill in skills:
                    terms.update(_letter_words(skill))
        terms = {term for term in terms if len(term.strip()) >= 2}
        matched = any(_term_matches(word, term) for word in words for term in terms)
        if kind == "organization":
            org_context_hits = sum(
                1 for w in words if any(_term_matches(w, term) for term in ORG_CONTEXT_WORDS)
            )
            if not matched or org_context_hits < MEANINGFUL_MIN_ORG_CONTEXT_MATCHES:
                display = org_name or "your organization"
                return cleaned, (
                    f"Describe what {display} does in {industry or 'your industry'} "
                    "(for example your services, products, clients or mission)."
                )
        elif kind == "listing":
            role_terms = terms | set(ROLE_CONTEXT_WORDS)
            if not any(_term_matches(word, term) for word in words for term in role_terms):
                return cleaned, (
                    f"{label} needs a few real sentences about the role "
                    "(responsibilities, tasks, the team or what you will learn)."
                )
    return cleaned, None


def validate_industry(value, *, required=True, custom_value="", legacy=None):
    label = "Industry"
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{label} contains invalid characters."
    choice = clean_text(raw)
    if not choice:
        return "", f"{label} is required." if required else None
    if choice == INDUSTRY_OTHER:
        custom_raw = custom_value if isinstance(custom_value, str) else ("" if custom_value is None else str(custom_value))
        custom = clean_text(custom_raw)
        if not custom:
            return choice, "Enter your industry when you choose Other (specify)."
        if "<" in custom or ">" in custom:
            return choice, f"{label} must be plain text."
        if len(custom) < INDUSTRY_MIN or len(custom) > INDUSTRY_MAX:
            return choice, f"Your industry must be between {INDUSTRY_MIN} and {INDUSTRY_MAX} characters."
        if digit_count(custom) or letter_count(custom) < 2 or not CUSTOM_INDUSTRY_RE.match(custom):
            return choice, "Your industry may contain letters, spaces, &, commas and hyphens only (no numbers)."
        if _is_repeated_noise(custom):
            return choice, "Your industry must contain meaningful text."
        final = _light_title(custom)
        return final, None
    if choice in INDUSTRY_OPTIONS:
        return choice, None
    if legacy and clean_text(legacy) == choice:
        return choice, None  # unchanged legacy value from the database
    return choice, f"Choose a valid {label.lower()}."


def validate_city(value, *, required=True):
    label = "City"
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{label} contains invalid characters."
    city = clean_text(raw)
    if not city:
        return "", f"{label} is required." if required else None
    if len(city) < CITY_MIN or len(city) > CITY_MAX:
        return city, f"{label} must be between {CITY_MIN} and {CITY_MAX} characters."
    if letter_count(city) < 2 or not CITY_RE.match(city):
        return city, f"{label} may contain letters, spaces, hyphens, apostrophes and periods only (no numbers)."
    if _is_repeated_noise(city):
        return city, f"{label} must contain meaningful text."
    return city, None


def validate_country(value, *, required=True, legacy=None):
    label = "Country"
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{label} contains invalid characters."
    country = clean_text(raw)
    if not country:
        return "", f"{label} is required." if required else None
    if country in COUNTRIES:
        return country, None
    if legacy and clean_text(legacy) == country:
        return country, None  # unchanged legacy value from the database
    return country, f"Choose a valid {label.lower()}."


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


def validate_org_type(value, *, required=True):
    label = "Organization type"
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{label} contains invalid characters."
    org_type = clean_text(raw)
    if not org_type:
        return "", f"{label} is required." if required else None
    if org_type not in ORGANIZATION_TYPES:
        return org_type, f"Choose a valid {label.lower()}."
    return org_type, None


# ---------- opportunity fields ----------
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
    if len(title) < TITLE_MIN:
        return title, f"{label} must be at least {TITLE_MIN} characters."
    if len(title) > TITLE_MAX:
        return title, f"{label} must be at most {TITLE_MAX} characters."
    if not has_letter(title):
        return title, f"{label} must contain at least one letter."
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
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", text):
        return None, text, f"{field_label} must be a valid date (YYYY-MM-DD)."
    try:
        return datetime.strptime(text, "%Y-%m-%d").date(), text, None
    except ValueError:
        return None, text, f"{field_label} must be a real calendar date."


def validate_deadline(value, *, required=False, must_be_future=False, not_past=False):
    label = "Deadline"
    parsed, text, err = parse_iso_date(value, field_label=label)
    if err:
        return None, text, err
    if parsed is None:
        return None, "", f"{label} is required." if required else None
    today = date.today()
    if must_be_future and parsed <= today:
        return parsed, text, f"{label} must be in the future."
    if not_past and parsed < today:
        return parsed, text, f"{label} must not be in the past."
    max_date = today.replace(year=today.year + MAX_DEADLINE_YEARS_AHEAD)
    if parsed > max_date:
        return parsed, text, f"{label} must be within {MAX_DEADLINE_YEARS_AHEAD} years from today."
    return parsed, text, None


def _validate_custom_skill(item):
    item = clean_text(item)
    if len(item) < SKILL_MIN:
        return item, f"Each skill must be at least {SKILL_MIN} characters."
    if len(item) > SKILL_MAX_LEN:
        return item, f"Each skill must be at most {SKILL_MAX_LEN} characters."
    if "<" in item or ">" in item:
        return item, "Skills must be plain text."
    if not has_letter(item) or not SKILL_RE.match(item):
        return item, "Skills may contain letters, numbers, spaces, and + # . / - (for example C++, C#, .NET, CI/CD)."
    return _light_title(item), None


def validate_skills(value, *, required=False):
    """Accept a comma-joined string or list; catalog + custom skills allowed."""
    label = "Required skills"
    if isinstance(value, (list, tuple)):
        raw_items = [clean_text(item) for item in value if clean_text(item)]
    else:
        raw = value if isinstance(value, str) else ("" if value is None else str(value))
        if has_control_chars_raw(raw):
            return "", f"{label} contains invalid characters."
        raw_items = [clean_text(part) for part in raw.split(",")] if raw.strip() else []
    items = raw_items
    if not any(items):
        if not items and required:
            return "", f"{label} are required to publish (provide at least one skill)."
        if not items:
            return "", None
    if len(items) > SKILLS_MAX_COUNT + SKILL_EARLY_GUARD_EXTRA:  # early guard before normalization
        return ", ".join(items), f"Provide no more than {SKILLS_MAX_COUNT} skills."
    known = {skill.casefold(): skill for skill in ALL_SKILLS}
    result = []
    seen = set()
    for raw_item in items:
        if not raw_item:
            return ", ".join(items), f"{label} contain an empty item. Remove extra commas."
        if raw_item.casefold() in known:
            item = known[raw_item.casefold()]
        else:
            item, err = _validate_custom_skill(raw_item)
            if err:
                return ", ".join(items), err
        key = item.casefold()
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    if len(result) < SKILLS_MIN_COUNT:
        return ", ".join(result), f"Provide at least {SKILLS_MIN_COUNT} skill."
    if len(result) > SKILLS_MAX_COUNT:
        return ", ".join(result), f"Provide no more than {SKILLS_MAX_COUNT} skills."
    return ", ".join(result), None


def validate_eligibility(value, *, required=False, legacy=None):
    label = "Eligibility"
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{label} contains invalid characters."
    eligibility = clean_text(raw)
    if not eligibility:
        return "", f"{label} is required to publish." if required else None
    if eligibility in ELIGIBILITY_OPTIONS:
        return eligibility, None
    if legacy and clean_text(legacy) == eligibility:
        return eligibility, None  # unchanged legacy free-text value
    return eligibility, f"Choose a valid {label.lower()} option."


def validate_app_instructions(value, *, required=False, field_label="Application instructions"):
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{field_label} contains invalid characters."
    text = clean_text(raw, collapse=False)
    if not text:
        return "", f"{field_label} is required." if required else None
    return validate_meaningful_text(
        text, min_chars=APP_INSTRUCTIONS_MIN, max_chars=APP_INSTRUCTIONS_MAX,
        min_words=APP_INSTRUCTIONS_MIN_WORDS, label=field_label,
        required=True, require_relevance=False,
    )


# ---------- aggregate cleaners ----------
def validate_organization_profile(data, *, legacy=None):
    """Validate/clean the organization profile. Returns (cleaned_dict, errors)."""
    cleaned = {}
    errors = {}
    legacy = legacy or {}

    name, err = validate_org_name(_pick(data, "organization_name"), required=True)
    cleaned["organization_name"] = name
    if err:
        errors["organization_name"] = err

    choice = _pick(data, "industry")
    custom = _pick(data, "industry_custom")
    industry, err = validate_industry(
        choice, required=True, custom_value=custom, legacy=legacy.get("industry")
    )
    cleaned["industry"] = industry
    cleaned["industry_choice"] = clean_text(choice)
    cleaned["industry_custom"] = clean_text(custom) if cleaned["industry_choice"] == INDUSTRY_OTHER else ""
    if err:
        errors["industry"] = err

    city, err = validate_city(_pick(data, "city"), required=True)
    cleaned["city"] = city
    if err:
        errors["city"] = err

    country, err = validate_country(
        _pick(data, "country"), required=True, legacy=legacy.get("country")
    )
    cleaned["country"] = country
    if err:
        errors["country"] = err
    cleaned["location"] = f"{city}, {country}" if city and country else ""

    org_type, err = validate_org_type(_pick(data, "organization_type"), required=True)
    cleaned["organization_type"] = org_type
    if err:
        errors["organization_type"] = err

    desc, err = validate_meaningful_text(
        _pick(data, "description"), min_chars=ORG_DESC_MIN, max_chars=ORG_DESC_MAX,
        min_words=ORG_DESC_MIN_WORDS, label="Description", required=True,
        require_relevance=True, kind="organization",
        industry=industry or clean_text(legacy.get("industry")),
        org_name=name or clean_text(legacy.get("organization_name")),
    )
    cleaned["description"] = desc
    if err:
        errors["description"] = err

    email, err = validate_email(_pick(data, "contact_email"), required=True, field_label="Contact email")
    cleaned["contact_email"] = email
    if err:
        errors["contact_email"] = err

    phone, err = validate_phone(_pick(data, "contact_phone"), required=False, field_label="Contact phone")
    cleaned["contact_phone"] = phone
    if err:
        errors["contact_phone"] = err

    website, err = validate_url(_pick(data, "website"), required=False, field_label="Website")
    cleaned["website"] = website
    if err:
        errors["website"] = err

    size, err = validate_org_size(_pick(data, "organization_size"), allowed_sizes=SIZE_OPTIONS)
    cleaned["organization_size"] = size
    if err:
        errors["organization_size"] = err

    contact_person_raw = _pick(data, "contact_person_name")
    if clean_text(contact_person_raw):
        cp, err = validate_person_name(contact_person_raw, required=True)
        cleaned["contact_person_name"] = cp
        if err:
            errors["contact_person_name"] = err

    return cleaned, errors


def validate_opportunity(data, *, require_publish_fields=False,
                         require_future_deadline=False, legacy=None):
    """Validate/clean an opportunity. Draft needs only a valid title."""
    cleaned = {}
    errors = {}
    legacy = legacy or {}

    title, err = validate_title(_pick(data, "title"), required=True)
    cleaned["title"] = title
    if err:
        errors["title"] = err

    desc_raw = _pick(data, "description")
    if require_publish_fields and not clean_text(desc_raw):
        err = "Description is required to publish."
        desc = ""
    else:
        desc, err = validate_meaningful_text(
            desc_raw, min_chars=OPP_DESC_MIN, max_chars=OPP_DESC_MAX,
            min_words=OPP_DESC_MIN_WORDS, label="Description",
            required=require_publish_fields, require_relevance=True,
            kind="listing", role_title=title,
            skills=_pick(data, "required_skills"),
            context_terms=[_pick(data, "type")],
        )
        if require_publish_fields and err == "Description is required.":
            err = "Description is required to publish."
    cleaned["description"] = desc
    if err:
        errors["description"] = err

    job_type, err = validate_enum(
        _pick(data, "type"), allowed=OPPORTUNITY_TYPES,
        field_label="Opportunity type", required=require_publish_fields,
    )
    if err == "Opportunity type is required." and require_publish_fields:
        err = "Opportunity type is required to publish."
    cleaned["type"] = job_type
    if err:
        errors["type"] = err

    remote, err = validate_enum(
        _pick(data, "remote_status"), allowed=REMOTE_OPTIONS,
        field_label="Work arrangement", required=require_publish_fields,
    )
    if err == "Work arrangement is required." and require_publish_fields:
        err = "Work arrangement is required to publish."
    cleaned["remote_status"] = remote
    if err:
        errors["remote_status"] = err

    location_required = require_publish_fields and remote != "remote"
    location, err = validate_location(
        _pick(data, "location"), required=location_required, field_label="Location"
    )
    if err == "Location is required." and require_publish_fields and location_required:
        err = "Location is required unless the role is remote."
    cleaned["location"] = location
    if err:
        errors["location"] = err

    skills, err = validate_skills(
        _pick(data, "required_skills"), required=require_publish_fields
    )
    cleaned["required_skills"] = skills
    if err:
        errors["required_skills"] = err

    eligibility, err = validate_eligibility(
        _pick(data, "eligibility"), required=require_publish_fields,
        legacy=legacy.get("eligibility"),
    )
    cleaned["eligibility"] = eligibility
    if err:
        errors["eligibility"] = err

    instructions, err = validate_app_instructions(_pick(data, "application_instructions"))
    cleaned["application_instructions"] = instructions
    if err:
        errors["application_instructions"] = err

    parsed_deadline, deadline_text, err = validate_deadline(
        _pick(data, "deadline"),
        required=require_publish_fields,
        must_be_future=require_future_deadline,
        not_past=(not require_future_deadline),
    )
    cleaned["deadline"] = deadline_text
    if err:
        errors["deadline"] = err
    elif parsed_deadline is not None and parsed_deadline < date.today():
        errors["deadline"] = "Deadline must not be in the past."

    return cleaned, errors


def validate_location(value, *, required=True, field_label="Location"):
    """Legency helper kept for callers that still validate a combined location."""
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{field_label} contains invalid characters."
    loc = clean_text(raw)
    if not loc:
        return "", f"{field_label} is required." if required else None
    if "<" in loc or ">" in loc:
        return loc, f"{field_label} must not contain '<' or '>'."
    if len(loc) < LOCATION_MIN:
        return loc, f"{field_label} must be at least {LOCATION_MIN} characters."
    if len(loc) > LOCATION_MAX:
        return loc, f"{field_label} must be at most {LOCATION_MAX} characters."
    if not has_letter(loc) or not LOCATION_RE.match(loc):
        return loc, f"{field_label} may contain letters, numbers, spaces, commas, periods, hyphens, and apostrophes."
    return loc, None


def validate_institution(value, *, field_label, required=True):
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{field_label} contains invalid characters."
    text = clean_text(raw)
    if not text:
        return "", f"{field_label} is required." if required else None
    if len(text) < INSTITUTION_MIN:
        return text, f"{field_label} must be at least {INSTITUTION_MIN} characters."
    if len(text) > INSTITUTION_MAX:
        return text, f"{field_label} must be at most {INSTITUTION_MAX} characters."
    if not ORG_NAME_ALLOWED_RE.match(text):
        return text, f"{field_label} may contain letters, numbers, spaces and & . , ' - ( ) only."
    if letter_count(text) < 2 or letter_count(text) <= digit_count(text):
        return text, f"{field_label} must contain more letters than numbers."
    if _is_repeated_noise(text):
        return text, f"{field_label} must contain real words, not repeated characters."
    return text, None


def graduation_year_range(today=None):
    year = (today or date.today()).year
    return year - GRAD_YEAR_YEARS_BACK, year + GRAD_YEAR_YEARS_AHEAD


def validate_graduation_year(value, *, required=True, today=None):
    text = clean_text(value)
    if not text:
        return None, "Graduation year is required." if required else None
    low, high = graduation_year_range(today)
    if not (len(text) == 4 and text.isdigit() and low <= int(text) <= high):
        return None, f"Enter a year between {low} and {high}."
    return int(text), None


def validate_student_skills(value):
    label = "Skills"
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{label} contain invalid characters."
    if not raw.strip():
        return "", None
    items = [clean_text(part) for part in raw.split(",")]
    items = [item for item in items if item]
    if len(items) > STUDENT_SKILLS_MAX_COUNT + SKILL_EARLY_GUARD_EXTRA:
        return ", ".join(items), f"Add no more than {STUDENT_SKILLS_MAX_COUNT} skills."
    known = {skill.casefold(): skill for skill in ALL_SKILLS}
    result, seen = [], set()
    for item in items:
        if item.casefold() in known:
            item = known[item.casefold()]
        else:
            item, err = _validate_custom_skill(item)
            if err:
                return raw.strip(), err
        if item.casefold() not in seen:
            seen.add(item.casefold())
            result.append(item)
    if len(result) > STUDENT_SKILLS_MAX_COUNT:
        return ", ".join(result), f"Add no more than {STUDENT_SKILLS_MAX_COUNT} skills."
    return ", ".join(result), None


def validate_student_profile(data, *, today=None):
    cleaned, errors = {}, {}
    checks = {
        "full_name": validate_full_name(_pick(data, "full_name")),
        "university": validate_institution(_pick(data, "university"), field_label="University"),
        "program": validate_institution(_pick(data, "program"), field_label="Program"),
        "skills": validate_student_skills(_pick(data, "skills")),
        "interests": validate_long_text(_pick(data, "interests"), required=False,
                                        min_len=INTERESTS_MIN, max_len=INTERESTS_MAX,
                                        field_label="Career interests"),
        "experience_summary": validate_meaningful_text(
            _pick(data, "experience_summary"), min_chars=ABOUT_MIN, max_chars=ABOUT_MAX,
            min_words=ABOUT_MIN_WORDS, label="About you", required=False),
    }
    for field, (value, error) in checks.items():
        cleaned[field] = value
        if error:
            errors[field] = error
    year, error = validate_graduation_year(_pick(data, "graduation_year"), today=today)
    cleaned["graduation_year"] = year
    if error:
        errors["graduation_year"] = error
    return cleaned, errors


def validate_admin_note(value, *, field_label="Reason"):
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", f"{field_label} contains invalid characters."
    text = clean_text(raw)
    if not text:
        return "", None
    if "<" in text or ">" in text:
        return text, f"{field_label} must be plain text and must not contain '<' or '>'."
    if len(text) > ADMIN_NOTE_MAX:
        return text, f"{field_label} must be at most {ADMIN_NOTE_MAX} characters."
    if not has_letter(text):
        return text, f"{field_label} must contain words, not only numbers or symbols."
    return text, None


def clean_search_query(value):
    return clean_text(value)[:SEARCH_QUERY_MAX]


# ---------- reporting & moderation (FR-27, FR-28) ----------
def validate_report_reason(value):
    raw = value if isinstance(value, str) else ("" if value is None else str(value))
    if has_control_chars_raw(raw):
        return "", "Reason contains invalid characters."
    reason = clean_text(raw)
    if not reason:
        return "", "Choose a reason for your report."
    if reason not in REPORT_REASONS:
        return reason, "Choose a valid report reason."
    return reason, None


def validate_report_description(value):
    return validate_meaningful_text(
        value,
        min_chars=REPORT_DESC_MIN,
        max_chars=REPORT_DESC_MAX,
        min_words=REPORT_DESC_MIN_WORDS,
        label="Details",
        required=False,
        require_relevance=False,
    )


def validate_report(data):
    """Validate/clean a listing report submission (FR-27)."""
    cleaned = {}
    errors = {}

    reason, err = validate_report_reason(_pick(data, "reason"))
    cleaned["reason"] = reason
    if err:
        errors["reason"] = err

    desc, err = validate_report_description(_pick(data, "description"))
    cleaned["description"] = desc or ""
    if err:
        errors["description"] = err

    return cleaned, errors
