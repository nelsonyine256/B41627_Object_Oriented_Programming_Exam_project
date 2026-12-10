"""Map the many category labels used by different sites onto one short list."""

from __future__ import annotations

# Order matters: the first rule that matches wins.
_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("Data & Analytics", ("data", "analyst", "analytics", "statistic", "machine learning",
                          "business intelligence")),
    ("DevOps & Cloud", ("devops", "sysadmin", "cloud", "site reliability", "infrastructure")),
    ("Software & IT", ("software", "developer", "programmer", "frontend", "backend", "full-stack",
                       "full stack", "mobile", "web ", "information and communications",
                       "ict", "qa", "quality assurance")),
    ("Design & Product", ("design", "ux", "product")),
    ("Humanitarian & Programmes", ("humanitarian", "program", "monitoring", "evaluation",
                                   "protection", "water sanitation", "health", "nutrition",
                                   "livelihood", "logistics", "grants", "advocacy",
                                   "education", "coordination")),
    ("Finance & Accounting", ("finance", "accounting", "accountant", "audit", "legal")),
    ("Marketing & Sales", ("marketing", "sales", "business development", "content",
                           "writing", "seo")),
    ("Customer Support", ("customer", "support", "service desk")),
    ("Management & Operations", ("management", "manager", "operations", "administration",
                                 "human resources", "hr ")),
]

CATEGORIES = [name for name, _ in _RULES] + ["Other"]


def normalise_category(raw_category: str = "", title: str = "") -> str:
    """Return one of ``CATEGORIES`` for a site's raw category and the job title.

    The raw category is tried first because it is usually more reliable; the
    job title is the fallback.
    """
    for text in (raw_category, title):
        lowered = f" {text.lower()} "
        if not text.strip():
            continue
        for category, keywords in _RULES:
            if any(keyword in lowered for keyword in keywords):
                return category
    return "Other"
