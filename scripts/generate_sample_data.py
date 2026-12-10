#!/usr/bin/env python3
"""Generate ``data/sample_jobs.csv`` - SYNTHETIC demo data (not real adverts).

The file lets the whole system run offline (the proposal's "fallback source")
and is what the unit tests, the demo dashboard and the report figures use.
Every company is fictional. A fixed random seed makes the file reproducible.

Run:  python scripts/generate_sample_data.py
"""

from __future__ import annotations

import csv
import math
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 2026
START = date(2026, 9, 7)   # a Monday
WEEKS = 12
OUT = Path(__file__).resolve().parent.parent / "data" / "sample_jobs.csv"

# category -> (titles, {skill: weight}, median annual USD, duty sentence)
CATEGORIES = {
    "Software Development": (
        ["Backend Engineer", "Full-Stack Developer", "Python Developer", "Mobile Developer",
         "Frontend Engineer", "Software Engineer", "API Developer"],
        {"Python": 9, "JavaScript": 7, "TypeScript": 5, "React": 5, "Node.js": 4, "Django": 4,
         "FastAPI": 3, "Java": 4, "SQL": 6, "PostgreSQL": 5, "Git": 6, "Docker": 4,
         "REST APIs": 5, "AWS": 4, "C#": 2, "PHP": 2, "Kotlin": 1, "Agile/Scrum": 3, "HTML/CSS": 3},
        78000, "You will design, build and maintain applications used by thousands of customers."),
    "Data": (
        ["Data Analyst", "Data Scientist", "BI Analyst", "Data Engineer", "Machine Learning Engineer",
         "Statistician", "Analytics Consultant"],
        {"Python": 9, "SQL": 9, "R": 4, "Excel": 6, "Power BI": 5, "Tableau": 4, "PostgreSQL": 4,
         "Pandas": 5, "Machine Learning": 5, "Statistics": 6, "Data Visualisation": 4, "Spark": 2,
         "Airflow": 2, "ETL": 3, "Generative AI": 2, "Deep Learning": 2, "Stata": 1, "NLP": 1, "Git": 3},
        68000, "You will turn raw information into insight that guides business decisions."),
    "DevOps / Sysadmin": (
        ["DevOps Engineer", "Cloud Engineer", "Site Reliability Engineer", "Platform Engineer",
         "Systems Administrator"],
        {"AWS": 8, "Azure": 4, "Google Cloud": 3, "Docker": 8, "Kubernetes": 7, "Terraform": 5,
         "Linux": 7, "CI/CD": 6, "Python": 5, "Git": 5, "SQL": 1},
        88000, "You will keep our systems fast, secure and automatically deployed."),
    "Design": (
        ["Product Designer", "UX Designer", "UI Designer", "Graphic Designer"],
        {"Figma": 9, "UX Research": 5, "HTML/CSS": 3, "Agile/Scrum": 3, "Excel": 1},
        55000, "You will shape how our products look and feel for real users."),
    "Marketing": (
        ["Digital Marketing Manager", "SEO Specialist", "Content Marketer", "Growth Marketer"],
        {"SEO/Digital Marketing": 8, "Google Analytics": 6, "Excel": 4, "Data Visualisation": 1,
         "Power BI": 1, "Customer Service": 1},
        50000, "You will plan campaigns and measure what brings new customers."),
    "Customer Support": (
        ["Customer Success Specialist", "Support Agent", "Technical Support Engineer"],
        {"Customer Service": 9, "Excel": 3, "SQL": 1, "Linux": 1},
        34000, "You will help customers solve problems quickly and kindly."),
    "Management / Operations": (
        ["Project Manager", "Operations Manager", "Programme Coordinator", "Business Analyst"],
        {"Project Management": 9, "Excel": 6, "Budgeting": 4, "Leadership": 5, "Stakeholder Engagement": 4,
         "Agile/Scrum": 3, "Power BI": 2, "Report Writing": 3, "SQL": 1},
        62000, "You will keep teams, budgets and deadlines on track."),
    "Finance / Legal": (
        ["Financial Analyst", "Accountant", "Credit Analyst", "Finance Officer"],
        {"Excel": 9, "Accounting": 7, "Budgeting": 5, "Power BI": 2, "SQL": 2, "Report Writing": 2},
        52000, "You will prepare accurate financial records and forecasts."),
    "Humanitarian & Programmes": (
        ["Monitoring and Evaluation Officer", "Data and Reporting Officer", "Programme Officer",
         "Information Management Officer", "Grants Officer", "Logistics Officer", "Research Officer"],
        {"Monitoring & Evaluation": 9, "KoboToolbox": 6, "Excel": 6, "Stata": 3, "SPSS": 3,
         "QGIS/GIS": 3, "Grant Management": 4, "Report Writing": 6, "Stakeholder Engagement": 4,
         "Project Management": 4, "Research Methods": 4, "Logistics & Procurement": 3,
         "Power BI": 2, "R": 2, "Python": 1, "SQL": 1},
        42000, "You will support communities by delivering and measuring development programmes."),
}

# (source label, weights per category, weekly volume, salary stated prob, salary scale)
SOURCES = {
    "remotive_sample": ({"Software Development": 8, "Data": 6, "DevOps / Sysadmin": 3, "Design": 2,
                         "Marketing": 2, "Customer Support": 2, "Management / Operations": 2,
                         "Finance / Legal": 1}, 22, 0.55, 1.0),
    "reliefweb_sample": ({"Humanitarian & Programmes": 10, "Management / Operations": 2, "Data": 2,
                          "Finance / Legal": 1}, 13, 0.0, 0.5),   # ReliefWeb does not publish pay
    "localboard_sample": ({"Finance / Legal": 4, "Management / Operations": 3, "Data": 3,
                           "Software Development": 3, "Marketing": 2, "Customer Support": 2}, 9, 0.30, 0.28),
}

COMPANIES = {
    "remotive_sample": ["Nimbus Labs", "Kilima Analytics", "Orbit Cloud", "BlueRiver Systems", "Savanna Soft",
                        "Pixelwave", "DataHarbor", "CodeCrafters", "Lumen Works", "Mara Digital",
                        "Zenith Apps", "Greenfield Tech", "Quartz Software", "Harbor Metrics"],
    "reliefweb_sample": ["Lake Region Relief Initiative", "Northern Uganda Health Alliance",
                         "Acholi Community Development Trust", "Nile Basin Livelihoods Network",
                         "East Africa Education Partnership", "Kampala Youth Futures",
                         "Rural Water and Sanitation Trust", "Karamoja Resilience Programme",
                         "West Nile Women's Network", "Teso Food Security Alliance",
                         "Busoga Child Protection Forum", "Albertine Climate Action Trust"],
    "localboard_sample": ["Pearl Microfinance", "Nile Agro Processors", "Rwenzori Telecoms",
                          "Victoria Insurance Group", "Kampala Retail Holdings", "Equator Logistics",
                          "Savannah Foods Ltd", "Source of the Nile Bank"],
}
LOCATIONS = {
    "remotive_sample": ["Worldwide", "USA Only", "Europe", "Africa", "Americas", "UK Only"],
    "reliefweb_sample": ["Gulu", "Lira", "Kitgum", "Arua", "Kampala", "Mbale", "Moroto"],
    "localboard_sample": ["Kampala", "Entebbe", "Jinja", "Mbarara", "Lira", "Gulu"],
}
RISING = {"Generative AI": 0.06, "Docker": 0.03, "Power BI": 0.03, "Kubernetes": 0.04, "FastAPI": 0.05}
FALLING = {"Tableau": -0.03, "PHP": -0.02}
PREMIUM = {"Kubernetes": 0.06, "Machine Learning": 0.07, "AWS": 0.04, "Generative AI": 0.08,
           "Deep Learning": 0.07, "Spark": 0.06, "Terraform": 0.05, "Excel": -0.03}
SENIORITY = [("", 1.0, 5), ("Junior ", 0.72, 2), ("Senior ", 1.28, 3), ("Lead ", 1.45, 1)]
RENDER = {"Go": "Golang"}
FILLER = ["We offer a collaborative culture and flexible working hours.",
          "Applications are reviewed on a rolling basis.",
          "You will join a friendly team that values learning.",
          "Strong written and spoken English is required.",
          "The role offers room to grow and take on new challenges."]
FX = {"USD": 1.0, "EUR": 1.08, "GBP": 1.27}


def weighted(rng, items):
    """Pick one key from {key: weight}."""
    keys = list(items)
    return rng.choices(keys, weights=[items[k] for k in keys])[0]


def salary_text(rng, usd_year, source):
    """Format a salary in one of the styles real adverts use."""
    if source == "localboard_sample":          # Uganda shillings per month
        low = round(usd_year / 12 / 0.00027 * 0.9, -5)
        high = round(usd_year / 12 / 0.00027 * 1.1, -5)
        style = rng.choice(["UGX {lo:,.0f} - {hi:,.0f} per month", "Ush {lo:,.0f} monthly",
                            "UGX {lo:,.0f} to {hi:,.0f} / month"])
        return style.format(lo=low, hi=high)
    if rng.random() < 0.06:                    # a few hourly rates
        hourly = usd_year / 2080
        return f"${round(hourly * 0.9):,} - ${round(hourly * 1.1):,} per hour"
    currency = rng.choices(["USD", "EUR", "GBP"], weights=[80, 12, 8])[0]
    amount = usd_year / FX[currency]
    low, high = round(amount * 0.9, -3), round(amount * 1.1, -3)
    symbol = {"USD": "$", "EUR": "€", "GBP": "£"}[currency]
    style = rng.choice(["{s}{lo:,.0f} - {s}{hi:,.0f}", "{s}{lok:.0f}k-{s}{hik:.0f}k per year",
                        "{c} {lo:,.0f} - {hi:,.0f} / year", "{s}{lok:.0f}k - {s}{hik:.0f}k"])
    return style.format(s=symbol, c=currency, lo=low, hi=high, lok=low / 1000, hik=high / 1000)


def make_description(rng, company, title, location, duty, skills):
    shown = [RENDER.get(s, s) for s in skills]
    must, nice = shown[: max(2, len(shown) - 1)], shown[max(2, len(shown) - 1):]
    text = (f"{company} is hiring a {title} ({location}). {duty} "
            f"Requirements: hands-on experience with {', '.join(must[:-1])} and {must[-1]}.")
    if nice:
        text += f" Nice to have: {', '.join(nice)}."
    return text + " " + rng.choice(FILLER)


def main() -> None:
    rng = random.Random(SEED)
    seen: set = set()
    rows, counters = [], {"remotive_sample": 1_700_000, "reliefweb_sample": 4_200_000, "localboard_sample": 0}

    for week in range(WEEKS):
        for source, (cat_weights, base, p_salary, scale) in SOURCES.items():
            n = max(3, round(base * (1 + 0.025 * week) + rng.gauss(0, 2)))
            for _ in range(n):
                counters[source] += 1
                country = "" if source == "remotive_sample" else "Uganda"
                for _attempt in range(50):  # genuinely different adverts must not look identical
                    cat = weighted(rng, cat_weights)
                    titles, pool, median, duty = CATEGORIES[cat]
                    prefix, mult, _w = rng.choices(SENIORITY, weights=[s[2] for s in SENIORITY])[0]
                    title = prefix + rng.choice(titles)
                    company = rng.choice(COMPANIES[source])
                    key = (title.lower(), company.lower(), country)
                    if key not in seen:
                        seen.add(key)
                        break
                # skill weights drift upward/downward over the 12 weeks
                drift = {s: max(0.2, w * (1 + RISING.get(s, 0) * week + FALLING.get(s, 0) * week))
                         for s, w in pool.items()}
                skills = []
                for _k in range(min(len(drift), rng.randint(3, 6))):
                    pick = weighted(rng, {s: w for s, w in drift.items() if s not in skills})
                    skills.append(pick)
                location = rng.choice(LOCATIONS[source])
                posted = START + timedelta(days=week * 7 + rng.choices(range(7), weights=[5, 5, 5, 5, 4, 1, 1])[0])
                text = ""
                if rng.random() < p_salary:
                    premium = 1 + sum(PREMIUM.get(s, 0) for s in skills)
                    usd = median * mult * premium * scale * math.exp(rng.gauss(0, 0.16))
                    text = salary_text(rng, usd, source)
                sid = (f"LB-{counters[source]:05d}" if source == "localboard_sample" else str(counters[source]))
                rows.append({
                    "source": source, "source_id": sid, "title": title, "company": company,
                    "category": cat, "location": location, "country": country,
                    "description": make_description(rng, company, title, location, duty, skills),
                    "url": f"https://example.com/sample-jobs/{source}/{sid}",
                    "posted_at": posted.isoformat(), "salary_text": text,
                })

    # --- inject duplicates: reposts on the same site and Uganda cross-postings
    originals = list(rows)
    for row in rng.sample(originals, 22):  # reposts: new id, slightly different formatting
        dup = dict(row)
        counters[row["source"]] += 1
        dup["source_id"] = (f"LB-{counters[row['source']]:05d}" if row["source"] == "localboard_sample"
                            else str(counters[row["source"]]))
        dup["title"] = rng.choice([row["title"].upper(), row["title"] + "!", row["title"].replace(" ", "  ")])
        dup["posted_at"] = (date.fromisoformat(row["posted_at"]) + timedelta(days=rng.randint(1, 3))).isoformat()
        rows.append(dup)
    uganda_local = [r for r in originals if r["source"] == "localboard_sample"
                    and r["category"] in ("Data", "Management / Operations")]
    for row in rng.sample(uganda_local, 10):  # same job advertised on two sites
        dup = dict(row)
        counters["reliefweb_sample"] += 1
        dup.update(source="reliefweb_sample", source_id=str(counters["reliefweb_sample"]), salary_text="")
        rows.append(dup)

    rows = [r for r in rows if date.fromisoformat(r["posted_at"]) <= START + timedelta(days=WEEKS * 7 - 1)]
    rows.sort(key=lambda r: (r["posted_at"], r["source"], r["source_id"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} rows to {OUT}")


if __name__ == "__main__":
    main()
