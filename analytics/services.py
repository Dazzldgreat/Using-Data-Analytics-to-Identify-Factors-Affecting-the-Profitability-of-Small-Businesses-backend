"""Parsing, sample data and analytics calculations (all monetary values are in Nigerian Naira)."""

import csv
import io
import math
import random
import re
from collections import defaultdict

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_ROWS = 5000
MONEY_FIELDS = ("revenue", "expenses", "marketing_spend")
NUMERIC_FIELDS = ("revenue", "expenses", "marketing_spend", "employees", "business_age")
OPTIONAL_NUMERIC = ("marketing_spend", "employees", "business_age")
FACTOR_FIELDS = ("marketing_spend", "employees", "business_age", "expenses", "revenue")
FIELD_LABELS = {
    "revenue": "Revenue",
    "marketing_spend": "Marketing spend",
    "employees": "Team size",
    "business_age": "Business age",
    "expenses": "Operating expenses",
}
FIELD_UNITS = {
    "revenue": "naira",
    "expenses": "naira",
    "marketing_spend": "naira",
    "employees": "people",
    "business_age": "years",
}
HEADER_ALIASES = {
    "business": "name",
    "business_name": "name",
    "company": "name",
    "sector": "industry",
    "sales": "revenue",
    "turnover": "revenue",
    "income": "revenue",
    "costs": "expenses",
    "cost": "expenses",
    "operating_expenses": "expenses",
    "marketing": "marketing_spend",
    "advertising": "marketing_spend",
    "staff": "employees",
    "team_size": "employees",
    "employee_count": "employees",
    "age": "business_age",
    "years": "business_age",
    "years_in_business": "business_age",
}
_NUMBER_CLEAN = re.compile(r"(₦|ngn|naira|\$|,|\s)", re.IGNORECASE)


def naira(value):
    sign = "-" if value < 0 else ""
    return f"{sign}₦{abs(value):,.0f}"


def _normalise_header(name):
    key = re.sub(r"[^a-z0-9]+", "_", (name or "").strip().lower()).strip("_")
    return HEADER_ALIASES.get(key, key)


def parse_number(raw):
    """Parse values like '₦1,250,000', 'N450000', 'NGN 3,000' or '12.5'."""
    text = _NUMBER_CLEAN.sub("", str(raw))
    if re.fullmatch(r"[nN]\d.*", text):
        text = text[1:]
    return float(text)


def clean_business(values, label="Value"):
    """Validate a mapping of business fields. Raises ValueError with a readable message."""
    name = str(values.get("name") or "").strip()[:120]
    industry = str(values.get("industry") or "").strip()[:80] or "Other"
    row = {"name": name, "industry": industry}
    for field in NUMERIC_FIELDS:
        value = values.get(field, "")
        if value is None or str(value).strip() == "":
            if field in OPTIONAL_NUMERIC:
                row[field] = 0.0
                continue
            raise ValueError(f"{label}: '{FIELD_LABELS[field].lower()}' is required.")
        try:
            number = parse_number(value)
        except (TypeError, ValueError):
            raise ValueError(f"{label}: '{FIELD_LABELS[field].lower()}' must be a number.") from None
        if not math.isfinite(number) or number < 0:
            raise ValueError(f"{label}: '{FIELD_LABELS[field].lower()}' must be a finite, non-negative number.")
        if number > 1e15:
            raise ValueError(f"{label}: '{FIELD_LABELS[field].lower()}' is too large.")
        row[field] = number
    row["employees"] = int(round(row["employees"]))
    row["business_age"] = round(row["business_age"], 1)
    for field in MONEY_FIELDS:
        row[field] = round(row[field], 2)
    return row


def parse_csv(text, max_rows=MAX_ROWS):
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("The CSV file needs a header row.")
    headers = {_normalise_header(name) for name in reader.fieldnames if name}
    missing = {"revenue", "expenses"} - headers
    if missing:
        raise ValueError("Required columns are missing: " + ", ".join(sorted(missing)) + ".")

    rows = []
    for line_number, raw in enumerate(reader, start=2):
        values = {_normalise_header(key): (value or "").strip() for key, value in raw.items() if key}
        if not any(values.values()):
            continue
        if len(rows) >= max_rows:
            raise ValueError(f"Upload no more than {max_rows} data rows.")
        rows.append(clean_business(values, label=f"Row {line_number}"))
    if not rows:
        raise ValueError("The CSV file has no data rows.")
    return rows


SAMPLE_INDUSTRIES = {
    # industry: (baseline annual revenue in naira, cost-ratio adjustment, name suffixes)
    "Retail": (18_000_000, 0.05, ["Stores", "Supermart", "Provisions", "Mini Mart"]),
    "Food & beverage": (15_000_000, 0.03, ["Kitchen", "Eatery", "Bakery", "Foods"]),
    "Professional services": (22_000_000, -0.07, ["Consulting", "Partners", "Associates", "Advisory"]),
    "Health & wellness": (19_000_000, -0.03, ["Pharmacy", "Clinic", "Wellness", "Diagnostics"]),
    "Technology": (30_000_000, -0.09, ["Tech Hub", "Digital", "Systems", "Labs"]),
    "Agriculture": (12_000_000, 0.07, ["Farms", "Agro Ventures", "Poultry", "Produce"]),
    "Fashion & tailoring": (9_000_000, 0.0, ["Couture", "Fabrics", "Stitches", "Wears"]),
    "Transport & logistics": (20_000_000, 0.04, ["Logistics", "Haulage", "Express", "Movers"]),
}
SAMPLE_PREFIXES = ["Sunrise", "Unity", "Golden", "Royal", "Eko", "Arewa", "Zenith", "Harmony", "Crystal",
                   "Evergreen", "Prime", "Bright", "Victory", "Pillar", "Oasis", "Heritage", "Delta", "Summit"]


def sample_rows(count=96, seed=17):
    """Deterministic demo dataset of Nigerian small businesses, values in naira."""
    rng = random.Random(seed)
    industries = list(SAMPLE_INDUSTRIES)
    rows = []
    used_names = set()
    for index in range(count):
        industry = industries[index % len(industries)]
        baseline, cost_adjustment, suffixes = SAMPLE_INDUSTRIES[industry]
        marketing = rng.randint(2, 60) * 50_000
        employees = rng.randint(2, 35)
        age = rng.randint(1, 20)
        revenue = baseline + marketing * 3.2 + employees * 260_000 + age * 320_000 + rng.randint(-6_000_000, 6_000_000)
        revenue = max(revenue, 2_500_000)
        expense_ratio = (0.86 + cost_adjustment - 0.09 * (marketing / 3_000_000) - 0.006 * age
                         + 0.0025 * employees + rng.uniform(-0.13, 0.13))
        expense_ratio = min(max(expense_ratio, 0.45), 1.08)
        name = f"{rng.choice(SAMPLE_PREFIXES)} {rng.choice(suffixes)}"
        while name in used_names:
            name = f"{rng.choice(SAMPLE_PREFIXES)} {rng.choice(suffixes)}"
        used_names.add(name)
        rows.append({
            "name": name,
            "industry": industry,
            "revenue": round(revenue, -3),
            "expenses": round(revenue * expense_ratio, -3),
            "marketing_spend": float(marketing),
            "employees": employees,
            "business_age": float(age),
        })
    return rows


def _correlation(x_values, y_values):
    n = len(x_values)
    if n < 2:
        return 0.0
    x_mean = sum(x_values) / n
    y_mean = sum(y_values) / n
    numerator = sum((x - x_mean) * (y - y_mean) for x, y in zip(x_values, y_values))
    x_variance = sum((x - x_mean) ** 2 for x in x_values)
    y_variance = sum((y - y_mean) ** 2 for y in y_values)
    denominator = math.sqrt(x_variance * y_variance)
    return numerator / denominator if denominator else 0.0


def _strength(coefficient):
    size = abs(coefficient)
    if size >= 0.7:
        return "Very strong"
    if size >= 0.5:
        return "Strong"
    if size >= 0.3:
        return "Moderate"
    if size >= 0.1:
        return "Weak"
    return "None"


def _median(values):
    ordered = sorted(values)
    n = len(ordered)
    if not n:
        return 0.0
    mid = n // 2
    return ordered[mid] if n % 2 else (ordered[mid - 1] + ordered[mid]) / 2


def _quartiles(rows, field):
    """Split businesses into four equal groups by a factor and report each group's average margin."""
    ordered = sorted(rows, key=lambda row: row[field])
    n = len(ordered)
    if n < 4:
        return []
    groups = []
    labels = ["Lowest 25%", "Lower-middle 25%", "Upper-middle 25%", "Highest 25%"]
    for quarter in range(4):
        group = ordered[quarter * n // 4:(quarter + 1) * n // 4]
        if not group:
            continue
        groups.append({
            "label": labels[quarter],
            "min": group[0][field],
            "max": group[-1][field],
            "businesses": len(group),
            "avg_margin": round(sum(row["profit_margin"] for row in group) / len(group), 2),
            "avg_profit": round(sum(row["profit"] for row in group) / len(group), 2),
        })
    return groups


def build_analytics(rows):
    enriched = []
    for row in rows:
        revenue = float(row["revenue"])
        expenses = float(row["expenses"])
        profit = revenue - expenses
        enriched.append({
            **row,
            "revenue": revenue,
            "expenses": expenses,
            "marketing_spend": float(row.get("marketing_spend") or 0),
            "employees": int(row.get("employees") or 0),
            "business_age": float(row.get("business_age") or 0),
            "profit": round(profit, 2),
            "profit_margin": round(profit / revenue * 100, 2) if revenue else 0.0,
        })

    count = len(enriched)
    total_revenue = sum(row["revenue"] for row in enriched)
    total_expenses = sum(row["expenses"] for row in enriched)
    total_profit = sum(row["profit"] for row in enriched)
    margins = [row["profit_margin"] for row in enriched]
    average_margin = sum(margins) / count if count else 0.0
    loss_making = sum(1 for row in enriched if row["profit"] < 0)

    industry_groups = defaultdict(list)
    for row in enriched:
        industry_groups[row["industry"]].append(row)
    industries = []
    for name, group in industry_groups.items():
        group_revenue = sum(row["revenue"] for row in group)
        group_profit = sum(row["profit"] for row in group)
        industries.append({
            "industry": name,
            "businesses": len(group),
            "revenue": round(group_revenue, 2),
            "expenses": round(sum(row["expenses"] for row in group), 2),
            "profit": round(group_profit, 2),
            "avg_revenue": round(group_revenue / len(group), 2),
            "avg_profit": round(group_profit / len(group), 2),
            "avg_margin": round(sum(row["profit_margin"] for row in group) / len(group), 2),
            "best_margin": round(max(row["profit_margin"] for row in group), 2),
            "worst_margin": round(min(row["profit_margin"] for row in group), 2),
            "loss_making": sum(1 for row in group if row["profit"] < 0),
            "revenue_share": round(group_revenue / total_revenue * 100, 2) if total_revenue else 0.0,
        })
    industries.sort(key=lambda item: item["avg_margin"], reverse=True)

    factors = []
    for field in FACTOR_FIELDS:
        coefficient = _correlation([row[field] for row in enriched], margins)
        factors.append({
            "factor": FIELD_LABELS[field],
            "field": field,
            "unit": FIELD_UNITS[field],
            "correlation": round(coefficient, 3),
            "strength": _strength(coefficient),
            "direction": "positive" if coefficient > 0 else "negative" if coefficient < 0 else "neutral",
            "average": round(sum(row[field] for row in enriched) / count, 2) if count else 0.0,
            "quartiles": _quartiles(enriched, field),
        })
    factors.sort(key=lambda item: abs(item["correlation"]), reverse=True)

    insights = []
    if count:
        if industries:
            top = industries[0]
            insights.append(
                f"{top['industry']} businesses lead with an average profit margin of {top['avg_margin']:.1f}%."
            )
            if len(industries) > 1:
                bottom = industries[-1]
                insights.append(
                    f"{bottom['industry']} has the lowest average margin at {bottom['avg_margin']:.1f}%, "
                    f"{top['avg_margin'] - bottom['avg_margin']:.1f} points behind the leader."
                )
        strongest = factors[0] if factors else None
        if strongest and abs(strongest["correlation"]) >= 0.15:
            margin_direction = "higher" if strongest["correlation"] > 0 else "lower"
            insights.append(
                f"{strongest['factor']} has the strongest relationship with profit margin "
                f"(r = {strongest['correlation']:+.2f}); higher values tend to align with {margin_direction} margins."
            )
            quartiles = strongest["quartiles"]
            if len(quartiles) == 4:
                insights.append(
                    f"Businesses in the highest quarter for {strongest['factor'].lower()} average a "
                    f"{quartiles[3]['avg_margin']:.1f}% margin, compared with {quartiles[0]['avg_margin']:.1f}% "
                    f"in the lowest quarter."
                )
        else:
            insights.append("No single numeric factor shows a strong linear relationship with profit margin yet.")
        if average_margin < 0:
            insights.append("Average profit margin is negative; expenses exceed revenue across the dataset on average.")
        else:
            insights.append(
                f"Businesses average a {average_margin:.1f}% profit margin, earning about "
                f"{naira(total_profit / count)} profit each."
            )
        if loss_making:
            insights.append(
                f"{loss_making} of {count} businesses ({loss_making / count * 100:.0f}%) are making a loss "
                f"and may need cost reviews."
            )

    return {
        "currency": "NGN",
        "summary": {
            "businesses": count,
            "total_revenue": round(total_revenue, 2),
            "total_expenses": round(total_expenses, 2),
            "total_profit": round(total_profit, 2),
            "average_profit_margin": round(average_margin, 2),
            "median_profit_margin": round(_median(margins), 2),
            "loss_making": loss_making,
            "profitable": count - loss_making,
            "industries": len(industries),
        },
        "industries": industries,
        "factors": factors,
        "businesses": enriched,
        "insights": insights,
    }


# ---------------------------------------------------------------- single-business assessment

INDUSTRY_CHOICES = list(SAMPLE_INDUSTRIES) + ["Manufacturing", "Construction", "Education", "Hospitality", "Other"]


def _enrich_row(row):
    revenue = float(row.get("revenue") or 0)
    expenses = float(row.get("expenses") or 0)
    marketing = float(row.get("marketing_spend") or 0)
    employees = int(row.get("employees") or 0)
    profit = revenue - expenses
    return {
        **row,
        "industry": row.get("industry") or "Other",
        "revenue": revenue,
        "expenses": expenses,
        "marketing_spend": marketing,
        "employees": employees,
        "business_age": float(row.get("business_age") or 0),
        "profit": profit,
        "profit_margin": profit / revenue * 100 if revenue else 0.0,
        "cost_ratio": expenses / revenue * 100 if revenue else 0.0,
        "marketing_share": marketing / revenue * 100 if revenue else 0.0,
        "revenue_per_employee": revenue / employees if employees else None,
    }


def _mean(values):
    values = [value for value in values if value is not None]
    return sum(values) / len(values) if values else None


def _group_stats(rows):
    if not rows:
        return None
    return {
        "businesses": len(rows),
        "profit_margin": _mean(row["profit_margin"] for row in rows),
        "cost_ratio": _mean(row["cost_ratio"] for row in rows),
        "marketing_share": _mean(row["marketing_share"] for row in rows),
        "revenue": _mean(row["revenue"] for row in rows),
        "profit": _mean(row["profit"] for row in rows),
        "employees": _mean(row["employees"] for row in rows),
        "business_age": _mean(row["business_age"] for row in rows),
        "revenue_per_employee": _mean(row["revenue_per_employee"] for row in rows),
    }


def _rounded(value):
    return round(value, 2) if isinstance(value, float) else value


def assess_business(row, reference_rows, source_label):
    """Compare one business with a reference dataset and produce plain-language recommendations."""
    you = _enrich_row(row)
    if you["revenue"] <= 0:
        raise ValueError("Enter revenue greater than ₦0 to analyse your business.")
    reference = [_enrich_row(item) for item in reference_rows if float(item.get("revenue") or 0) > 0]
    if not reference:
        raise ValueError("There is no benchmark data to compare against.")

    industry_key = you["industry"].strip().lower()
    peers = [item for item in reference if item["industry"].strip().lower() == industry_key]
    use_peers = len(peers) >= 3
    ordered = sorted(reference, key=lambda item: item["profit_margin"], reverse=True)
    top = ordered[:max(1, len(ordered) // 4)]

    overall = _group_stats(reference)
    industry = _group_stats(peers) if use_peers else None
    leaders = _group_stats(top)
    compare = industry or overall
    compare_name = peers[0]["industry"] if use_peers else "all businesses"
    compare_label = f"{compare_name} average" if use_peers else "overall average"

    margin = you["profit_margin"]
    below = sum(1 for item in reference if item["profit_margin"] < margin)
    equal = sum(1 for item in reference if item["profit_margin"] == margin)
    percentile = (below + equal / 2) / len(reference) * 100

    if you["profit"] < 0:
        status, tone = "Loss-making", "bad"
    elif percentile >= 75:
        status, tone = "Top performer", "good"
    elif percentile >= 50:
        status, tone = "Above average", "good"
    elif percentile >= 25:
        status, tone = "Below average", "warn"
    else:
        status, tone = "Needs attention", "bad"

    margins = [item["profit_margin"] for item in reference]
    factor_r = {field: _correlation([item[field] for item in reference], margins) for field in FACTOR_FIELDS}

    recommendations = []
    target_margin = compare["profit_margin"]
    if you["profit"] < 0:
        gap = you["expenses"] - you["revenue"]
        recommendations.append({
            "tone": "bad",
            "title": "Get back to break-even",
            "detail": f"Expenses are {naira(gap)} higher than revenue. Cut costs by at least {naira(gap)} "
                      f"or grow revenue by the same amount at current costs to stop losing money.",
        })
    if margin < target_margin:
        cut = you["expenses"] - you["revenue"] * (1 - target_margin / 100)
        if cut > 0 and you["expenses"] > 0:
            recommendations.append({
                "tone": "warn",
                "title": f"Close the gap to the {compare_label}",
                "detail": f"Reducing operating expenses by {naira(cut)} ({cut / you['expenses'] * 100:.1f}%) would lift "
                          f"your margin from {margin:.1f}% to the {compare_label} of {target_margin:.1f}%.",
            })
    else:
        recommendations.append({
            "tone": "good",
            "title": "Your margin beats the benchmark",
            "detail": f"At {margin:.1f}%, your margin is {margin - target_margin:.1f} points above the {compare_label} "
                      f"({target_margin:.1f}%). Protect it by keeping cost growth below revenue growth.",
        })

    if you["cost_ratio"] > leaders["cost_ratio"] + 3:
        recommendations.append({
            "tone": "warn",
            "title": "Operating costs are high relative to revenue",
            "detail": f"You spend {you['cost_ratio']:.1f}% of revenue on operating costs, while the most profitable 25% "
                      f"of businesses spend {leaders['cost_ratio']:.1f}%. Review your largest cost lines (stock, rent, "
                      f"fuel, salaries) for savings.",
        })

    if factor_r["marketing_spend"] > 0.1 and you["marketing_share"] < leaders["marketing_share"]:
        extra = (leaders["marketing_share"] - you["marketing_share"]) / 100 * you["revenue"]
        recommendations.append({
            "tone": "info",
            "title": "Test a bigger marketing budget",
            "detail": f"Marketing spend is positively linked to margins in the benchmark (r = {factor_r['marketing_spend']:+.2f}). "
                      f"Top performers put {leaders['marketing_share']:.1f}% of revenue into marketing versus your "
                      f"{you['marketing_share']:.1f}%, about {naira(extra)} more per year. Try a small increase and track results.",
        })
    elif you["marketing_share"] > max(leaders["marketing_share"] * 1.5, 1) and factor_r["marketing_spend"] <= 0.1:
        recommendations.append({
            "tone": "info",
            "title": "Check your marketing return",
            "detail": f"You spend {you['marketing_share']:.1f}% of revenue on marketing, well above top performers "
                      f"({leaders['marketing_share']:.1f}%). Measure which channels bring paying customers and cut the rest.",
        })

    average_rpe = compare["revenue_per_employee"]
    if you["revenue_per_employee"] and average_rpe and you["revenue_per_employee"] < average_rpe * 0.8:
        recommendations.append({
            "tone": "warn",
            "title": "Improve revenue per staff member",
            "detail": f"Each staff member brings in about {naira(you['revenue_per_employee'])} a year, compared with "
                      f"{naira(average_rpe)} for {compare_name}. Look at scheduling, training and roles before adding staff.",
        })

    if 0 < you["business_age"] < 3 and factor_r["business_age"] > 0.15:
        recommendations.append({
            "tone": "info",
            "title": "Margins usually improve with experience",
            "detail": "In the benchmark, older businesses tend to earn higher margins. As a young business, focus on "
                      "steady cash flow, repeat customers and better supplier terms as you grow.",
        })

    def metric(key, label, unit, better):
        return {
            "key": key, "label": label, "unit": unit, "better": better,
            "you": _rounded(you[key]),
            "average": _rounded(compare[key]),
            "top": _rounded(leaders[key]),
        }

    return {
        "business": {key: _rounded(value) for key, value in you.items()},
        "status": status,
        "tone": tone,
        "percentile": round(percentile, 1),
        "source": source_label,
        "compare_label": compare_label,
        "benchmarks": {
            "overall": {key: _rounded(value) for key, value in overall.items()},
            "industry": {key: _rounded(value) for key, value in industry.items()} if industry else None,
            "top": {key: _rounded(value) for key, value in leaders.items()},
        },
        "comparisons": [
            metric("profit_margin", "Profit margin", "percent", "higher"),
            metric("cost_ratio", "Costs as % of revenue", "percent", "lower"),
            metric("marketing_share", "Marketing as % of revenue", "percent", "neutral"),
            metric("revenue", "Annual revenue", "naira", "higher"),
            metric("revenue_per_employee", "Revenue per staff member", "naira", "higher"),
            metric("employees", "Team size", "people", "neutral"),
            metric("business_age", "Business age", "years", "neutral"),
        ],
        "recommendations": recommendations[:6],
    }
