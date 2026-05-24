from typing import Dict, Any

from app.services.azure_openai_client import generate_json


VALID_LEVELS = ["High", "Medium", "Low", "Unknown"]


def _normalize_level(value: str, default: str = "Medium") -> str:
    if not value:
        return default

    cleaned = str(value).strip().title()

    if cleaned in VALID_LEVELS:
        return cleaned

    return default


def evaluate_campaign_signals(company: Dict[str, Any], request) -> Dict[str, Any]:
    classification = company.get("classification") or {}
    contacts = company.get("contacts") or []

    prompt = f"""
You are the Campaign Signal Agent in an Agentic AI Ad Space Monetization system.

Business objective:
A media company wants to identify brands that are likely to spend on:
- digital advertising
- festive campaigns
- regional expansion campaigns
- product launch campaigns
- brand awareness campaigns
- sponsorships
- customer acquisition campaigns
- performance marketing campaigns

Campaign goal:
{request.campaign_goal}

Target region:
{request.region}

Selected industries:
{request.industries}

Company data:
{company}

Industry classification output:
{classification}

Available contacts:
{contacts}

Important instructions:
1. Do not require external news confirmation unless it is present in the company metadata.
2. If explicit funding/news/launch data is unavailable, infer cautiously from:
   - industry type
   - employee size
   - website or LinkedIn presence
   - market-facing business model
   - regional relevance
   - available marketing contacts
   - classification output
3. Do not over-score companies with weak brand presence.
4. For ad-space monetization, consumer-facing or growth-oriented businesses usually have stronger campaign potential.
5. B2B companies can still be relevant if they sell to enterprises and need brand awareness, events, or regional campaigns.

Evaluate these campaign signals:
1. Seasonal campaign fit
2. Regional expansion likelihood
3. Growth momentum
4. Hiring or scaling signal
5. Product/service launch possibility
6. Brand awareness need
7. Digital marketing relevance
8. Media buying potential
9. Sponsorship potential
10. Customer acquisition potential

Return valid JSON only:
{{
  "seasonal_campaign_signal": "High | Medium | Low | Unknown",
  "regional_expansion_signal": "High | Medium | Low | Unknown",
  "growth_signal": "High | Medium | Low | Unknown",
  "hiring_signal": "High | Medium | Low | Unknown",
  "launch_signal": "High | Medium | Low | Unknown",
  "brand_awareness_need": "High | Medium | Low | Unknown",
  "digital_campaign_fit": "High | Medium | Low | Unknown",
  "media_buying_potential": "High | Medium | Low | Unknown",
  "sponsorship_potential": "High | Medium | Low | Unknown",
  "customer_acquisition_potential": "High | Medium | Low | Unknown",
  "best_campaign_angle": "string",
  "recommended_media_package": "string",
  "signal_summary": "short business explanation",
  "overall_signal_strength": "High | Medium | Low | Unknown"
}}
"""

    result = generate_json(prompt=prompt, model=request.gpt_model)

    if not isinstance(result, dict):
        result = {}

    result["seasonal_campaign_signal"] = _normalize_level(
        result.get("seasonal_campaign_signal"),
        "Medium",
    )
    result["regional_expansion_signal"] = _normalize_level(
        result.get("regional_expansion_signal"),
        "Medium",
    )
    result["growth_signal"] = _normalize_level(
        result.get("growth_signal"),
        "Medium",
    )
    result["hiring_signal"] = _normalize_level(
        result.get("hiring_signal"),
        "Unknown",
    )
    result["launch_signal"] = _normalize_level(
        result.get("launch_signal"),
        "Unknown",
    )
    result["brand_awareness_need"] = _normalize_level(
        result.get("brand_awareness_need"),
        "Medium",
    )
    result["digital_campaign_fit"] = _normalize_level(
        result.get("digital_campaign_fit"),
        "Medium",
    )
    result["media_buying_potential"] = _normalize_level(
        result.get("media_buying_potential"),
        "Medium",
    )
    result["sponsorship_potential"] = _normalize_level(
        result.get("sponsorship_potential"),
        "Medium",
    )
    result["customer_acquisition_potential"] = _normalize_level(
        result.get("customer_acquisition_potential"),
        "Medium",
    )

    result.setdefault(
        "best_campaign_angle",
        "Regional brand awareness and digital customer acquisition campaign",
    )
    result.setdefault(
        "recommended_media_package",
        "Digital display ads, sponsored content, regional campaign placement, and performance marketing package",
    )
    result.setdefault(
        "signal_summary",
        "Campaign signals evaluated using company metadata, industry classification, region relevance, brand presence, and available contacts.",
    )
    result["overall_signal_strength"] = _normalize_level(
        result.get("overall_signal_strength"),
        "Medium",
    )

    company["signals"] = result

    return company