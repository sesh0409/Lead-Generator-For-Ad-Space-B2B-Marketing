from typing import List, Dict, Any

from app.services.apollo_client import apollo_client


INDUSTRY_KEYWORDS = {
    "Retail": [
        "retail",
        "ecommerce",
        "fashion",
        "apparel",
        "consumer brand",
        "shopping",
        "D2C",
        "omnichannel",
        "store expansion",
    ],
    "FMCG": [
        "FMCG",
        "consumer goods",
        "personal care",
        "food products",
        "beverages",
        "home care",
        "packaged goods",
    ],
    "Automobile": [
        "automobile",
        "EV",
        "two wheeler",
        "car dealer",
        "mobility",
        "auto components",
        "vehicle sales",
    ],
    "Real Estate": [
        "real estate",
        "property developer",
        "residential projects",
        "commercial property",
        "construction",
        "housing",
    ],
    "Healthcare": [
        "hospital",
        "clinic",
        "diagnostics",
        "healthcare provider",
        "healthtech",
        "pharmacy",
        "medical services",
    ],
    "Education": [
        "edtech",
        "school",
        "university",
        "coaching",
        "online learning",
        "higher education",
        "training institute",
    ],
    "FinTech": [
        "fintech",
        "payments",
        "lending",
        "wealthtech",
        "insurtech",
        "digital finance",
        "banking",
    ],
    "Travel & Hospitality": [
        "hotel",
        "travel",
        "tourism",
        "resort",
        "airline",
        "hospitality",
        "vacation",
    ],
    "Consumer Electronics": [
        "electronics",
        "mobile",
        "gadgets",
        "consumer technology",
        "appliances",
        "smart devices",
    ],
    "Insurance": [
        "insurance",
        "broker",
        "agency",
        "health insurance",
        "general insurance",
        "life insurance",
        "insurtech",
    ],
}


def _safe_int(value, default=0):
    try:
        if value is None or isinstance(value, bool):
            return default

        if isinstance(value, int):
            return value

        if isinstance(value, float):
            return int(value)

        if isinstance(value, str):
            cleaned = (
                value.replace("$", "")
                .replace(",", "")
                .replace("USD", "")
                .strip()
            )

            if not cleaned:
                return default

            return int(float(cleaned))

        return default

    except Exception:
        return default


def get_keywords_for_industries(industries: List[str]) -> List[str]:
    keywords = []

    for industry in industries:
        keywords.extend(INDUSTRY_KEYWORDS.get(industry, [industry]))

    return list(set(keywords))


def has_brand_presence(company: Dict[str, Any]) -> bool:
    website = (
        company.get("website")
        or company.get("website_url")
        or company.get("organization_website_url")
        or ""
    )

    linkedin = (
        company.get("linkedin_url")
        or company.get("linkedin")
        or company.get("linkedin_profile_url")
        or ""
    )

    name = company.get("name") or company.get("company_name") or ""

    return bool(str(website).strip() or str(linkedin).strip() or str(name).strip())


def business_filter_score(company: Dict[str, Any], request) -> int:
    """
    Scores business eligibility instead of hard rejecting every missing field.
    This keeps your frontend filters at:
    Minimum Revenue USD = 1000000
    Minimum Employee Size = 50
    """

    score = 0

    revenue = _safe_int(company.get("annual_revenue_usd"), 0)
    employees = _safe_int(company.get("employee_count"), 0)

    if revenue >= request.min_annual_revenue_usd:
        score += 35
    elif revenue == 0:
        score += 20

    if employees >= request.min_employees:
        score += 35
    elif employees == 0:
        score += 20

    if has_brand_presence(company):
        score += 20

    if company.get("industry"):
        score += 10

    return score


def passes_business_filters(company: Dict[str, Any], request) -> bool:
    """
    Only hard rejects companies with no brand presence when brand presence is required.
    Revenue and employee filters are treated as preferred filters because Apollo often
    does not expose those values for every valid company.
    """

    company_name = company.get("name") or "Unknown Company"

    if request.branded_organization_required and not has_brand_presence(company):
        print(f"[DISCOVERY] Hard rejected no brand presence: {company_name}")
        return False

    revenue = _safe_int(company.get("annual_revenue_usd"), 0)
    employees = _safe_int(company.get("employee_count"), 0)

    if revenue and revenue < request.min_annual_revenue_usd:
        print(
            f"[DISCOVERY] Revenue below preferred threshold but keeping: "
            f"{company_name} | revenue={revenue}"
        )

    if employees and employees < request.min_employees:
        print(
            f"[DISCOVERY] Employee count below preferred threshold but keeping: "
            f"{company_name} | employees={employees}"
        )

    return True


async def discover_companies(request) -> List[Dict[str, Any]]:
    """
    Discovers live companies dynamically from Apollo.
    No mock data is used anywhere.

    Important:
    - Minimum Revenue USD and Employee Size remain active as scoring preferences.
    - Missing Apollo revenue/employee values do not cause all companies to be dropped.
    """

    print("[DISCOVERY] Starting company discovery")
    print("[DISCOVERY] Region:", request.region)
    print("[DISCOVERY] Industries:", request.industries)
    print("[DISCOVERY] Min Revenue:", request.min_annual_revenue_usd)
    print("[DISCOVERY] Min Employees:", request.min_employees)

    if request.database_provider.lower() != "apollo":
        raise ValueError("Currently only Apollo database provider is implemented.")

    discovered_companies: List[Dict[str, Any]] = []

    industries = request.industries or []

    if not industries:
        raise ValueError("At least one industry must be selected.")

    per_industry_limit = max(
        request.lead_count * 3,
        request.lead_count + 10,
        15,
    )

    for industry in industries:
        try:
            companies = await apollo_client.search_companies(
                region=request.region,
                industry=industry,
                max_companies=per_industry_limit,
            )

            print(
                f"[DISCOVERY] Apollo returned {len(companies or [])} companies "
                f"for industry={industry}"
            )

            for company in companies or []:
                if not isinstance(company, dict):
                    continue

                company["requested_industry"] = industry
                company["region"] = company.get("region") or request.region
                company["industry"] = company.get("industry") or industry

                company["industry_keywords"] = INDUSTRY_KEYWORDS.get(
                    industry,
                    [industry],
                )

                company["annual_revenue_usd"] = _safe_int(
                    company.get("annual_revenue_usd"),
                    0,
                )

                company["employee_count"] = _safe_int(
                    company.get("employee_count"),
                    0,
                )

                company["business_filter_score"] = business_filter_score(
                    company,
                    request,
                )

                company["discovery_metadata"] = {
                    "source": "Apollo.io",
                    "region": request.region,
                    "industry_classification": industry,
                    "keyword_match_count": len(INDUSTRY_KEYWORDS.get(industry, [])),
                    "min_revenue_preference": request.min_annual_revenue_usd,
                    "min_employee_preference": request.min_employees,
                    "business_filter_score": company["business_filter_score"],
                }

                discovered_companies.append(company)

        except Exception as error:
            print(f"[DISCOVERY] Failed for industry={industry}: {error}")

    print("[DISCOVERY] Raw discovered companies:", len(discovered_companies))

    deduplicated = {}
    final_companies: List[Dict[str, Any]] = []

    for company in discovered_companies:
        unique_key = (
            company.get("id")
            or company.get("website")
            or company.get("linkedin_url")
            or company.get("name")
        )

        if not unique_key:
            continue

        normalized_key = str(unique_key).strip().lower()

        if normalized_key in deduplicated:
            continue

        deduplicated[normalized_key] = True

        if passes_business_filters(company, request):
            final_companies.append(company)

    print("[DISCOVERY] Companies after deduplication/filtering:", len(final_companies))

    final_companies = sorted(
        final_companies,
        key=lambda x: (
            x.get("business_filter_score") or 0,
            x.get("annual_revenue_usd") or 0,
            x.get("employee_count") or 0,
        ),
        reverse=True,
    )

    final_limit = max(request.lead_count * 3, request.lead_count, 10)

    final_companies = final_companies[:final_limit]

    print("[DISCOVERY] Final companies sent to orchestrator:", len(final_companies))

    return final_companies