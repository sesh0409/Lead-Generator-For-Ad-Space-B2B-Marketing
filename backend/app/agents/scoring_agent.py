from typing import Dict, Any, Optional

from app.services.azure_openai_client import generate_json


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None:
            return default

        if isinstance(value, bool):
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


def _normalize_score(value: Any, default: int = 0) -> int:
    score = _safe_int(value, default)

    if score < 0:
        return 0

    if score > 100:
        return 100

    return score


def _derive_priority(score: int) -> str:
    if score >= 80:
        return "High"

    if score >= 60:
        return "Medium"

    return "Low"


def _get_company_revenue(company: Dict[str, Any]) -> Optional[int]:
    revenue = company.get("annual_revenue_usd")

    parsed = _safe_int(revenue, default=0)

    if parsed > 0:
        return parsed

    return None


def _is_branded_company(company: Dict[str, Any]) -> bool:
    website = (company.get("website") or "").strip()
    linkedin_url = (company.get("linkedin_url") or "").strip()
    name = (company.get("name") or "").strip()

    if website or linkedin_url:
        return True

    return len(name) > 3


def score_company(company: Dict[str, Any], request) -> Dict[str, Any]:
    existing_revenue = _get_company_revenue(company)
    employee_count = _safe_int(company.get("employee_count"), default=0)
    contacts = company.get("contacts") or []
    classification = company.get("classification") or {}
    signals = company.get("signals") or {}

    prompt = f"""
You are the Lead Scoring Agent for an Ad Space Monetization system.

Business context:
A media company wants to find brands that are likely to spend on advertising,
digital campaigns, sponsorships, festive promotions, launch campaigns, or regional branding.

The lead must be evaluated for commercial ad-sales potential.

User filters:
- Target region: {request.region}
- Selected industries: {request.industries}
- Minimum preferred annual revenue: USD {request.min_annual_revenue_usd}
- Minimum preferred employee count: {request.min_employees}
- Branded organization required: {request.branded_organization_required}
- Strong market presence required: {request.market_presence_required}

Company data:
{company}

Classification output:
{classification}

Campaign signal output:
{signals}

Known values:
- Existing annual revenue from Apollo: {existing_revenue}
- Employee count from Apollo: {employee_count}
- Number of marketing contacts found: {len(contacts)}

Important scoring guidance:
1. Do not reject a company only because Apollo revenue is missing.
2. If revenue is missing, estimate revenue cautiously using employee count, industry,
   brand maturity, website presence, LinkedIn presence, market-facing business model,
   and campaign relevance.
3. If employee count is below the minimum threshold, reduce the score.
4. If the company has no website or LinkedIn URL, reduce brand presence score.
5. If marketing contacts are available, increase contact availability score.
6. If industry and region match the user's filters, increase score.
7. If campaign signals are High, increase campaign signal score.
8. Avoid over-scoring unknown, very small, or non-market-facing companies.

Score components:
- industry_fit_score: 0 to 20
- region_fit_score: 0 to 15
- employee_strength_score: 0 to 10
- revenue_strength_score: 0 to 10
- brand_presence_score: 0 to 15
- campaign_signal_score: 0 to 20
- contact_availability_score: 0 to 10

Total lead_score must be between 0 and 100.

Priority rules:
- High: score >= 80
- Medium: score between 60 and 79
- Low: score below 60

Return valid JSON only:
{{
  "lead_score": 0,
  "priority": "High | Medium | Low",
  "industry_fit_score": 0,
  "region_fit_score": 0,
  "employee_strength_score": 0,
  "revenue_strength_score": 0,
  "brand_presence_score": 0,
  "campaign_signal_score": 0,
  "contact_availability_score": 0,
  "estimated_annual_revenue_usd": null,
  "revenue_confidence": "High | Medium | Low | Unknown",
  "passes_minimum_filters": true,
  "reason": "short explanation of why this lead received this score"
}}
"""

    result = generate_json(prompt=prompt, model=request.gpt_model)

    if not isinstance(result, dict):
        result = {}

    lead_score = _normalize_score(result.get("lead_score"), default=0)

    result["lead_score"] = lead_score
    result["priority"] = result.get("priority") or _derive_priority(lead_score)

    if result["priority"] not in ["High", "Medium", "Low"]:
        result["priority"] = _derive_priority(lead_score)

    if not result.get("reason"):
        result["reason"] = "Lead evaluated using industry fit, region fit, company size, brand presence, campaign signals, and contact availability."

    if not result.get("estimated_annual_revenue_usd"):
        result["estimated_annual_revenue_usd"] = existing_revenue

    if not result.get("revenue_confidence"):
        result["revenue_confidence"] = "High" if existing_revenue else "Unknown"

    if "passes_minimum_filters" not in result:
        result["passes_minimum_filters"] = True

    company["scoring"] = result

    return company


def passes_hard_filters(company: Dict[str, Any], request) -> bool:
    """
    Final hard-filter logic.

    This is intentionally flexible on revenue because Apollo may not always return
    revenue fields. Revenue should not block all leads when missing.
    """

    employee_count = _safe_int(company.get("employee_count"), default=0)
    existing_revenue = _get_company_revenue(company)

    scoring = company.get("scoring") or {}
    estimated_revenue = _safe_int(
        scoring.get("estimated_annual_revenue_usd"),
        default=0,
    )

    lead_score = _safe_int(scoring.get("lead_score"), default=0)

    if employee_count > 0 and employee_count < request.min_employees:
        return False

    if existing_revenue is not None and existing_revenue < request.min_annual_revenue_usd:
        return False

    if existing_revenue is None and estimated_revenue > 0:
        if estimated_revenue < request.min_annual_revenue_usd:
            return False

    if request.branded_organization_required and not _is_branded_company(company):
        return False

    if scoring.get("passes_minimum_filters") is False and lead_score < 60:
        return False

    return True