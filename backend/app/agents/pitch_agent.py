from typing import Dict, Any

from app.services.azure_openai_client import generate_text


def _get_best_contact_title(company: Dict[str, Any]) -> str:
    contacts = company.get("contacts") or []

    if not contacts:
        return "Head of Marketing or Brand Manager"

    priority_titles = [
        "Chief Marketing Officer",
        "CMO",
        "Head of Marketing",
        "Marketing Director",
        "Brand Manager",
        "Growth Manager",
        "Digital Marketing Manager",
        "Performance Marketing Manager",
    ]

    for title in priority_titles:
        for contact in contacts:
            contact_title = contact.get("title") or ""

            if title.lower() in contact_title.lower():
                return contact_title

    return contacts[0].get("title") or "Marketing Decision Maker"


def generate_pitch(company: Dict[str, Any], request) -> Dict[str, Any]:
    classification = company.get("classification") or {}
    signals = company.get("signals") or {}
    scoring = company.get("scoring") or {}

    best_contact_title = _get_best_contact_title(company)

    prompt = f"""
You are the Pitch Agent in an Agentic AI Ad Space Monetization system.

Your role:
Create a practical, sales-ready pitch recommendation for a media company's
marketing or ad-sales team.

Business context:
The media company sells ad inventory, sponsorship slots, digital campaigns,
regional branding opportunities, launch promotion packages, and seasonal campaign placements.

Campaign goal:
{request.campaign_goal}

Target region:
{request.region}

Selected industries:
{request.industries}

Recommended decision maker:
{best_contact_title}

Company data:
{company}

Industry classification output:
{classification}

Campaign signal output:
{signals}

Lead scoring output:
{scoring}

Write a concise pitch recommendation with the following structure:

1. Prospect Fit:
Explain in one sentence why this company is a relevant ad-space prospect.

2. Campaign Angle:
Suggest the best campaign angle. Examples:
- festive campaign
- regional expansion campaign
- product launch promotion
- brand awareness campaign
- digital performance campaign
- sponsorship campaign
- customer acquisition campaign

3. Recommended Contact:
Mention which role should be contacted first.

4. Outreach Pitch:
Write a 2 to 3 sentence pitch that the marketing team can use as a starting point.

Rules:
- Keep it business-friendly.
- Do not sound too generic.
- Do not overpromise.
- Do not mention that AI generated the pitch.
- Do not use markdown tables.
- Keep the total response under 180 words.
"""

    pitch = generate_text(
        prompt=prompt,
        model=request.gpt_model,
        temperature=0.35,
    )

    company["recommended_pitch"] = pitch
    company["pitch_metadata"] = {
        "agent": "Pitch Agent",
        "recommended_contact_title": best_contact_title,
        "pitch_source": "OpenAI",
    }

    return company