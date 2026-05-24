from typing import Dict, Any

from app.services.azure_openai_client import generate_json


def _safe_bool(value, default: bool = True) -> bool:
    if isinstance(value, bool):
        return value

    if isinstance(value, str):
        return value.strip().lower() in ["true", "yes", "1"]

    return default


def classify_company(company: Dict[str, Any], request) -> Dict[str, Any]:
    prompt = f"""
You are the Industry Classification Agent for an Agentic AI Ad Space Monetization system.

Business objective:
A media company wants to identify branded organizations that are likely to spend on:
- digital advertising
- regional branding
- product launch campaigns
- festive campaigns
- sponsorships
- customer acquisition campaigns
- performance marketing campaigns

Your role:
Classify the company into the closest industry, evaluate whether it matches the selected industry filters,
and assess whether it looks like a market-facing branded organization.

Target region:
{request.region}

Selected industries:
{request.industries}

Preferred qualification filters:
- Preferred annual revenue: USD {request.min_annual_revenue_usd}
- Preferred employee count: {request.min_employees}
- Branded organization required: {request.branded_organization_required}
- Strong market presence required: {request.market_presence_required}

Important instruction:
Do NOT fail classification only because annual revenue is missing.
Apollo may not always return revenue. In that case, use company name, website, LinkedIn URL,
employee count, industry, keywords, business maturity, and market-facing signals.

Company data:
{company}

Industry keyword guidance:
- Retail: retail, ecommerce, fashion, apparel, consumer brand, D2C, shopping, omnichannel, store expansion
- FMCG: consumer goods, packaged food, beverages, personal care, home care, packaged goods
- Automobile: EV, automobile, vehicle, mobility, dealership, auto components, two wheeler, car sales
- Real Estate: real estate, property developer, residential project, commercial real estate, housing, construction
- Healthcare: hospital, diagnostics, healthtech, pharmacy, clinic, healthcare provider
- Education: edtech, school, university, coaching, online learning, training institute
- FinTech: payments, lending, banking, wealthtech, digital finance, insurtech
- Travel & Hospitality: hotel, resort, airline, tourism, travel, hospitality
- Consumer Electronics: gadgets, mobile, appliances, smart devices, electronics, consumer technology
- Insurance: insurance, insurer, broker, agency, insurtech, policy distribution

Evaluate:
1. Best classified industry
2. Whether it matches any user-selected industry
3. Whether region appears relevant
4. Whether it looks like a branded organization
5. Market presence strength
6. Business maturity
7. Ad-space relevance

Return valid JSON only:
{{
  "classified_industry": "string",
  "region_match": true,
  "industry_match": true,
  "is_branded_organization": true,
  "market_presence_level": "High | Medium | Low | Unknown",
  "business_maturity": "Enterprise | Mid-market | Small Business | Unknown",
  "ad_relevance": "High | Medium | Low",
  "revenue_available": true,
  "employee_count_available": true,
  "qualification_reason": "short explanation",
  "passes_classification": true
}}
"""

    result = generate_json(prompt=prompt, model=request.gpt_model)

    if not isinstance(result, dict):
        result = {}

    result.setdefault("classified_industry", company.get("industry") or "Unknown")
    result.setdefault("region_match", True)
    result.setdefault("industry_match", True)
    result.setdefault("is_branded_organization", bool(company.get("website") or company.get("linkedin_url")))
    result.setdefault("market_presence_level", "Unknown")
    result.setdefault("business_maturity", "Unknown")
    result.setdefault("ad_relevance", "Medium")
    result.setdefault("revenue_available", bool(company.get("annual_revenue_usd")))
    result.setdefault("employee_count_available", bool(company.get("employee_count")))
    result.setdefault(
        "qualification_reason",
        "Company classified using Apollo company metadata, industry signals, region, brand presence, and available size indicators."
    )
    result.setdefault("passes_classification", True)

    result["region_match"] = _safe_bool(result.get("region_match"), True)
    result["industry_match"] = _safe_bool(result.get("industry_match"), True)
    result["is_branded_organization"] = _safe_bool(
        result.get("is_branded_organization"),
        bool(company.get("website") or company.get("linkedin_url")),
    )
    result["passes_classification"] = _safe_bool(
        result.get("passes_classification"),
        True,
    )

    company["classification"] = result

    return company