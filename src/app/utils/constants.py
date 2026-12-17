"""Single source of truth for validation limits and word lists.

Imported by ``src/app/utils/validators.py`` (which re-exports the names so existing
imports keep working) and by controllers/templates that need option lists.
"""
from __future__ import annotations

# ---------- general text limits ----------
ROLES = ("student", "employer")
EMAIL_MAX = 120  # users.email / employer_profiles.contact_email are VARCHAR(120)
FULL_NAME_MIN = 2
FULL_NAME_MAX = 60
PASSWORD_MIN = 8
PASSWORD_MAX = 64

ORG_NAME_MIN = 2
ORG_NAME_MAX = 100
ORG_DESC_MIN = 50
ORG_DESC_MAX = 1500
INDUSTRY_MIN = 2
INDUSTRY_MAX = 60
CITY_MIN = 2
CITY_MAX = 60
COUNTRY_MAX = 100
LOCATION_MIN = 2
LOCATION_MAX = 120  # employer_profiles.location is VARCHAR(120)
PHONE_MIN_DIGITS = 7
PHONE_MAX_DIGITS = 15
WEBSITE_MAX = 255
CONTACT_NAME_MIN = 2
CONTACT_NAME_MAX = 60

TITLE_MIN = 3
TITLE_MAX = 100  # app-side limit; DB allows 150
OPP_DESC_MIN = 50
OPP_DESC_MAX = 5000
OPP_LOCATION_MIN = 2
OPP_LOCATION_MAX = 120
SKILL_MIN = 2
SKILL_MAX_LEN = 40
SKILLS_MIN_COUNT = 1
SKILLS_MAX_COUNT = 15
ELIGIBILITY_MIN = 20
ELIGIBILITY_MAX = 500
APP_INSTRUCTIONS_MIN = 20
APP_INSTRUCTIONS_MAX = 1000
ORG_DESC_MIN_WORDS = 10
OPP_DESC_MIN_WORDS = 10
APP_INSTRUCTIONS_MIN_WORDS = 4
MAX_DEADLINE_YEARS_AHEAD = 2

# Phase 5 moderation/reporting input limits
REPORT_DESC_MIN = 10
REPORT_DESC_MAX = 1000
REPORT_DESC_MIN_WORDS = 2
ADMIN_NOTE_MAX = 500

# ---------- field/storage limits kept for legacy names ----------
CONTACT_PHONE_FIELD_MAX = 40  # employer_profiles.contact_phone is VARCHAR(30/40 in older DBs)
ORG_SIZE_FIELD_MAX = 30       # employer_profiles.organization_size is VARCHAR(30)
ORG_TYPE_FIELD_MAX = 20       # organization_type enum value length
DOMAIN_LABEL_MAX = 63
TLD_MIN_LENGTH = 2
PERSONAL_TOKEN_MIN_LENGTH = 4
SKILL_EARLY_GUARD_EXTRA = 5

# ---------- HTML5 mirror patterns (passed from Python to avoid Jinja escapes) ----------
NAME_HTML_PATTERN = r"[A-Za-z\u00C0-\u024F\u0600-\u06FF .'-]{2,60}"
EMAIL_HTML_PATTERN = (
    r"[A-Za-z](?:[A-Za-z0-9]|[._+\-](?=[A-Za-z0-9]))*@[A-Za-z][A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+){0,2}\.[A-Za-z]{2,10}"
)
PHONE_HTML_PATTERN = r"[+0-9()\s-]{7,25}"

# ---------- meaningful-text heuristic thresholds (offline, deterministic) ----------
MEANINGFUL_MIN_LETTER_RATIO = 0.70
MEANINGFUL_MAX_WORD_LENGTH = 25
MEANINGFUL_REPEAT_RUN_LIMIT = 3
MEANINGFUL_MAX_NO_VOWEL_RATIO = 0.15
MEANINGFUL_MIN_AVG_WORD_LENGTH = 2
MEANINGFUL_MAX_AVG_WORD_LENGTH = 14
MEANINGFUL_MIN_UNIQUE_RATIO = 0.4
MEANINGFUL_MIN_COMMON_RATIO = 0.15
MEANINGFUL_MIN_ORG_CONTEXT_MATCHES = 2

# ---------- fixed option lists ----------
SIZE_OPTIONS = ("1-10", "11-50", "51-200", "201-500", "501-1000", "1000+")
ORGANIZATION_TYPES = ("Startup", "National", "International")

INDUSTRY_OTHER = "Other (specify)"
INDUSTRY_OPTIONS = (
    "Accounting & Consulting",
    "Aerospace & Aviation",
    "Agriculture & Food",
    "Architecture & Design",
    "Artificial Intelligence & Data Science",
    "Automotive",
    "Banking & Finance",
    "Biotechnology & Pharmaceuticals",
    "Construction & Engineering",
    "Consumer Goods",
    "Cybersecurity",
    "Education & Training",
    "Energy & Utilities",
    "Environmental Services",
    "Gaming",
    "Government & Public Sector",
    "Healthcare & Hospitals",
    "Hospitality & Tourism",
    "Human Resources & Recruitment",
    "Information Technology & Services",
    "Insurance",
    "Legal Services",
    "Logistics & Transportation",
    "Manufacturing",
    "Marketing & Advertising",
    "Media & Entertainment",
    "Non-profit & NGOs",
    "Oil & Gas",
    "Publishing & Journalism",
    "Real Estate",
    "Renewable Energy",
    "Research & Development",
    "Retail & E-commerce",
    "Software & Technology",
    "Sports & Fitness",
    "Telecommunications",
    INDUSTRY_OTHER,
)

# Egypt is first because the portal is Egypt-focused; the rest are alphabetical.
COUNTRIES = (
    "Egypt",
    "Afghanistan", "Albania", "Algeria", "Andorra", "Angola", "Antigua and Barbuda",
    "Argentina", "Armenia", "Australia", "Austria", "Azerbaijan", "Bahamas", "Bahrain",
    "Bangladesh", "Barbados", "Belarus", "Belgium", "Belize", "Benin", "Bhutan",
    "Bolivia", "Bosnia and Herzegovina", "Botswana", "Brazil", "Brunei", "Bulgaria",
    "Burkina Faso", "Burundi", "Cabo Verde", "Cambodia", "Cameroon", "Canada",
    "Central African Republic", "Chad", "Chile", "China", "Colombia", "Comoros",
    "Congo", "Costa Rica", "Croatia", "Cuba", "Cyprus", "Czechia", "Denmark",
    "Djibouti", "Dominica", "Dominican Republic", "Ecuador", "El Salvador",
    "Equatorial Guinea", "Eritrea", "Estonia", "Eswatini", "Ethiopia", "Fiji",
    "Finland", "France", "Gabon", "Gambia", "Georgia", "Germany", "Ghana", "Greece",
    "Grenada", "Guatemala", "Guinea", "Guinea-Bissau", "Guyana", "Haiti", "Honduras",
    "Hungary", "Iceland", "India", "Indonesia", "Iran", "Iraq", "Ireland", "Israel",
    "Italy", "Jamaica", "Japan", "Jordan", "Kazakhstan", "Kenya", "Kiribati", "Kuwait",
    "Kyrgyzstan", "Laos", "Latvia", "Lebanon", "Lesotho", "Liberia", "Libya",
    "Liechtenstein", "Lithuania", "Luxembourg", "Madagascar", "Malawi", "Malaysia",
    "Maldives", "Mali", "Malta", "Marshall Islands", "Mauritania", "Mauritius",
    "Mexico", "Micronesia", "Moldova", "Monaco", "Mongolia", "Montenegro", "Morocco",
    "Mozambique", "Myanmar", "Namibia", "Nauru", "Nepal", "Netherlands", "New Zealand",
    "Nicaragua", "Niger", "Nigeria", "North Korea", "North Macedonia", "Norway", "Oman",
    "Pakistan", "Palau", "Panama", "Papua New Guinea", "Paraguay", "Peru",
    "Philippines", "Poland", "Portugal", "Qatar", "Romania", "Russia", "Rwanda",
    "Saint Kitts and Nevis", "Saint Lucia", "Saint Vincent and the Grenadines",
    "Samoa", "San Marino", "Sao Tome and Principe", "Saudi Arabia", "Senegal",
    "Serbia", "Seychelles", "Sierra Leone", "Singapore", "Slovakia", "Slovenia",
    "Solomon Islands", "Somalia", "South Africa", "South Korea", "South Sudan",
    "Spain", "Sri Lanka", "Sudan", "Suriname", "Sweden", "Switzerland", "Syria",
    "Taiwan", "Tajikistan", "Tanzania", "Thailand", "Timor-Leste", "Togo", "Tonga",
    "Trinidad and Tobago", "Tunisia", "Turkey", "Turkmenistan", "Tuvalu", "Uganda",
    "Ukraine", "United Arab Emirates", "United Kingdom", "United States", "Uruguay",
    "Uzbekistan", "Vanuatu", "Vatican City", "Venezuela", "Vietnam", "Yemen",
    "Zambia", "Zimbabwe",
)

ELIGIBILITY_OPTIONS = (
    "Open to all students",
    "1st-year students",
    "2nd-year students",
    "3rd-year students",
    "4th-year / final-year students",
    "Final-year students and fresh graduates",
    "Fresh graduates (0-1 year)",
    "Graduates (any experience)",
    "Postgraduate (Master's/PhD) students",
)

# Existing repo values, kept for backwards compatibility.
OPPORTUNITY_TYPES = ("internship", "full_time", "part_time", "training", "other")
REMOTE_OPTIONS = ("on_site", "remote", "hybrid")
REPORT_REASONS = (
    "suspicious_scam", "misleading_information", "inappropriate_content",
    "discriminatory", "other",
)

# ---------- skills picker ----------
SKILLS_BY_CATEGORY = {
    "Programming": (
        "Python", "Java", "JavaScript", "TypeScript", "C", "C++", "C#", "Go", "Rust",
        "PHP", "Kotlin", "Swift", "R", "MATLAB", "SQL",
    ),
    "Web": (
        "HTML", "CSS", "React", "Angular", "Vue.js", "Node.js", "Django", "Flask",
        "Spring Boot", ".NET", "REST APIs",
    ),
    "Mobile": ("Android Development", "iOS Development", "Flutter", "React Native"),
    "Data and AI": (
        "Data Analysis", "Machine Learning", "Deep Learning", "NLP", "Computer Vision",
        "Data Visualization", "Power BI", "Tableau", "Excel", "Statistics", "Pandas",
        "TensorFlow", "PyTorch",
    ),
    "Databases": ("MySQL", "PostgreSQL", "MongoDB", "Oracle", "Firebase"),
    "Cloud and DevOps": (
        "Git", "GitHub", "Docker", "Kubernetes", "AWS", "Azure", "Google Cloud",
        "Linux", "CI/CD", "Networking", "Cybersecurity",
    ),
    "Engineering and design": (
        "AutoCAD", "SolidWorks", "Embedded Systems", "IoT", "UI/UX Design", "Figma",
        "Adobe Photoshop", "Adobe Illustrator",
    ),
    "Business and marketing": (
        "Digital Marketing", "SEO", "Content Writing", "Social Media Management",
        "Project Management", "Business Analysis", "Accounting", "Financial Analysis",
        "Sales", "Customer Service",
    ),
    "Soft skills": (
        "Communication", "Teamwork", "Problem Solving", "Time Management", "Leadership",
        "Critical Thinking", "Creativity", "Adaptability", "Presentation Skills",
    ),
}
ALL_SKILLS = tuple(dict.fromkeys(
    skill for skills in SKILLS_BY_CATEGORY.values() for skill in skills
))

# ---------- password strength ----------
PASSWORD_SPECIAL_CHARS = "!@#$%^&*()_+-=[]{};':\",.<>/?\\|`~"
COMMON_PASSWORDS = frozenset({
    "password", "password1", "password123", "passw0rd", "12345678", "123456789",
    "1234567890", "qwerty123", "qwertyuiop", "iloveyou", "admin123", "admin1234",
    "welcome1", "welcome123", "letmein", "monkey", "football", "dragon123",
    "sunshine", "princess", "abc12345", "11111111", "00000000", "password12",
})

# ---------- meaningful-text heuristics ----------
STOP_WORDS = frozenset({
    "the", "and", "of", "to", "in", "for", "with", "we", "our", "is", "are", "a", "an",
    "on", "at", "by", "as", "that", "this", "you", "will", "your", "from", "be", "been",
    "have", "has", "our", "us", "who", "what", "which", "their", "they", "it", "its",
    "or", "but", "not", "can", "all", "more", "also", "into", "about", "after", "before",
})
ORG_CONTEXT_WORDS = frozenset({
    "we", "our", "company", "organizations", "organization", "team", "teams", "mission",
    "services", "service", "products", "product", "customers", "customer", "clients",
    "client", "founded", "provide", "provides", "offer", "offers", "specialize",
    "specialises", "specializes", "business", "staff", "employees", "work", "works",
})
ROLE_CONTEXT_WORDS = frozenset({
    "responsibilities", "responsibility", "intern", "internship", "role", "position",
    "develop", "developer", "development", "design", "support", "learn", "assist",
    "tasks", "task", "project", "team", "work", "working", "experience", "opportunity",
    "training", "trainee", "build", "ship", "features", "code", "campaign", "research",
    "analyze", "analysis", "customer", "clients", "students", "requirements",
})

# One keyword set per dropdown industry (Other uses its custom words).
INDUSTRY_KEYWORDS = {
    "Accounting & Consulting": ("account", "audit", "tax", "bookkeeping", "consult", "finance", "financial"),
    "Aerospace & Aviation": ("aerospace", "aviation", "aircraft", "airline", "flight", "airport"),
    "Agriculture & Food": ("agriculture", "farm", "food", "crop", "harvest", "agronomy"),
    "Architecture & Design": ("architecture", "architect", "design", "building", "interior", "planning"),
    "Artificial Intelligence & Data Science": ("ai", "artificial", "intelligence", "machine", "learning", "data", "model", "algorithm"),
    "Automotive": ("automotive", "vehicle", "car", "manufactur", "assembly", "electric"),
    "Banking & Finance": ("bank", "banking", "financial", "finance", "loans", "payments", "investment", "credit"),
    "Biotechnology & Pharmaceuticals": ("biotech", "biotechnology", "pharma", "pharmaceutical", "clinical", "laboratory", "drug"),
    "Construction & Engineering": ("construction", "engineering", "contractor", "infrastructure", "site", "civil"),
    "Consumer Goods": ("consumer", "goods", "product", "brand", "retail", "household"),
    "Cybersecurity": ("cyber", "security", "threat", "vulnerability", "encryption", "network"),
    "Education & Training": ("education", "training", "student", "teacher", "learning", "course", "university", "school"),
    "Energy & Utilities": ("energy", "utility", "power", "electricity", "gas", "water"),
    "Environmental Services": ("environment", "environmental", "sustainab", "recycl", "waste", "climate"),
    "Gaming": ("game", "gaming", "player", "console", "esports", "interactive"),
    "Government & Public Sector": ("government", "public", "municipal", "civil", "policy", "citizen"),
    "Healthcare & Hospitals": ("health", "healthcare", "patient", "clinical", "medical", "care", "hospital", "doctor"),
    "Hospitality & Tourism": ("hotel", "hospitality", "tourism", "travel", "guest", "restaurant"),
    "Human Resources & Recruitment": ("human", "resources", "recruit", "hiring", "talent", "employee", "hr"),
    "Information Technology & Services": ("it", "technology", "tech", "software", "support", "systems", "digital", "services"),
    "Insurance": ("insurance", "insurer", "policy", "claim", "coverage", "risk"),
    "Legal Services": ("legal", "law", "lawyer", "attorney", "court", "compliance"),
    "Logistics & Transportation": ("logistics", "transport", "shipping", "delivery", "fleet", "supply"),
    "Manufacturing": ("manufactur", "factory", "production", "assembly", "industrial", "plant"),
    "Marketing & Advertising": ("marketing", "advertis", "campaign", "brand", "social", "media"),
    "Media & Entertainment": ("media", "entertainment", "film", "music", "publish", "content"),
    "Non-profit & NGOs": ("nonprofit", "non-profit", "ngo", "charity", "community", "volunteer", "foundation"),
    "Oil & Gas": ("oil", "gas", "petroleum", "refinery", "energy", "drilling"),
    "Publishing & Journalism": ("publish", "journalism", "editorial", "news", "magazine", "book"),
    "Real Estate": ("real", "estate", "property", "housing", "tenant", "realty"),
    "Renewable Energy": ("renewable", "solar", "wind", "energy", "clean", "power"),
    "Research & Development": ("research", "development", "lab", "experiment", "innovation", "scientist"),
    "Retail & E-commerce": ("retail", "ecommerce", "e-commerce", "store", "shop", "online", "customer"),
    "Software & Technology": ("software", "app", "platform", "cloud", "data", "digital", "development", "it", "solutions", "technology", "product", "engineering"),
    "Sports & Fitness": ("sport", "fitness", "athlete", "gym", "training", "coach"),
    "Telecommunications": ("telecom", "telecommunication", "network", "mobile", "broadband", "connection"),
}

INSTITUTION_MIN = 2
INSTITUTION_MAX = 100
GRAD_YEAR_YEARS_BACK = 10
GRAD_YEAR_YEARS_AHEAD = 6
STUDENT_SKILLS_MAX_COUNT = 20
STUDENT_SKILLS_FIELD_MAX = 500
INTERESTS_MIN = 3
INTERESTS_MAX = 500
ABOUT_MIN = 10
ABOUT_MAX = 1500
ABOUT_MIN_WORDS = 3
ADMIN_NOTE_MAX = 255
SEARCH_QUERY_MAX = 100
LOGIN_PASSWORD_MAX = 128
INSTITUTION_HTML_PATTERN = r"[A-Za-z0-9\u00C0-\u024F\u0600-\u06FF &.,'()\-]{2,100}"
EMAIL_LOCAL_MAX = 64
EMAIL_DOMAIN_NAME_MIN = 2
EMAIL_TLD_MAX = 10
EMAIL_DOMAIN_LABELS_MAX = 4
