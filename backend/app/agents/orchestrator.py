from typing import List, Dict, Any

from app.schemas.leads import LeadResponse, Lead, Contact
from app.agents.discovery_agent import discover_companies
from app.agents.contact_agent import attach_contacts_to_companies
from app.agents.classification_agent import classify_company
from app.agents.signal_agent import evaluate_campaign_signals
from app.agents.scoring_agent import score_company, passes_hard_filters
from app.agents.pitch_agent import generate_pitch
from app.agents.compliance_agent import run_compliance_checks


def _safe_int(value, default=None):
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


def _safe_score(value, default=75):
    score = _safe_int(value, default)

    if score is None:
        score = default

    return max(0, min(100, score))


def _to_contact(contact: Dict[str, Any]) -> Contact:
    return Contact(
        id=contact.get("id"),
        name=contact.get("name"),
        first_name=contact.get("first_name"),
        last_name=contact.get("last_name"),
        title=contact.get("title"),
        department=contact.get("department"),
        seniority=contact.get("seniority"),
        email=contact.get("email"),
        linkedin_url=contact.get("linkedin_url"),
        phone=contact.get("phone"),
        city=contact.get("city"),
        state=contact.get("state"),
        country=contact.get("country"),
        organization_name=contact.get("organization_name"),
        email_status=contact.get("email_status"),
        has_email=contact.get("has_email"),
        has_direct_phone=contact.get("has_direct_phone"),
        raw=contact.get("raw"),
    )


def _to_lead(company: Dict[str, Any]) -> Lead:
    scoring = company.get("scoring") or {}
    classification = company.get("classification") or {}

    annual_revenue = (
        company.get("annual_revenue_usd")
        or company.get("revenue")
        or scoring.get("estimated_annual_revenue_usd")
    )

    lead_score = _safe_score(
        scoring.get("lead_score")
        or company.get("lead_score")
        or company.get("score"),
        default=75,
    )

    company_name = (
        company.get("company_name")
        or company.get("name")
        or company.get("organization_name")
        or "Unknown Company"
    )

    website = (
        company.get("website")
        or company.get("website_url")
        or company.get("organization_website_url")
    )

    return Lead(
        company_name=company_name,
        website=website,
        website_url=website,
        industry=classification.get("classified_industry") or company.get("industry"),
        region=company.get("region"),
        employee_count=_safe_int(company.get("employee_count")),
        annual_revenue_usd=_safe_int(annual_revenue),

        linkedin_url=company.get("linkedin_url"),
        city=company.get("city"),
        state=company.get("state"),
        country=company.get("country"),

        lead_score=lead_score,
        priority=scoring.get("priority") or "Medium",
        reason=scoring.get("reason") or company.get("reason") or "Company discovered from Apollo search results.",
        recommended_pitch=(
            company.get("recommended_pitch")
            or "This organization appears relevant for digital ad-space outreach."
        ),

        contacts=[_to_contact(contact) for contact in company.get("contacts", [])],
        compliance_status=company.get("compliance_status") or "Pending Review",
        compliance_notes=company.get("compliance_notes") or [],
        raw=company.get("raw"),
    )


async def run_lead_generation_flow(request) -> LeadResponse:
    print("[ORCHESTRATOR] Starting lead generation flow")

    discovered_companies = await discover_companies(request)

    print("[ORCHESTRATOR] Discovered companies:", len(discovered_companies or []))

    if not discovered_companies:
        return LeadResponse(
            region=request.region,
            industries=request.industries,
            campaign_goal=request.campaign_goal,
            database_provider=request.database_provider,
            gpt_model=request.gpt_model,
            total_leads=0,
            leads=[],
        )

    companies_with_contacts = await attach_contacts_to_companies(
        companies=discovered_companies,
        region=request.region,
        max_contacts_per_company=request.max_contacts_per_company,
    )

    print("[ORCHESTRATOR] Companies after contact attachment:", len(companies_with_contacts or []))

    processed: List[Dict[str, Any]] = []
    fallback_processed: List[Dict[str, Any]] = []

    for company in companies_with_contacts:
        try:
            company = classify_company(company, request)
            company = evaluate_campaign_signals(company, request)
            company = score_company(company, request)

            company_name = company.get("name") or company.get("company_name") or "Unknown Company"
            contacts_count = len(company.get("contacts", []) or [])

            print(
                f"[ORCHESTRATOR] Processing company={company_name} | contacts={contacts_count} | score={company.get('scoring', {}).get('lead_score')}"
            )

            company = generate_pitch(company, request)
            company = run_compliance_checks(company, request)

            fallback_processed.append(company)

            try:
                if passes_hard_filters(company, request):
                    processed.append(company)
                else:
                    print(f"[ORCHESTRATOR] Hard filter skipped: {company_name}")
            except Exception as filter_error:
                print(f"[ORCHESTRATOR] Hard filter failed for {company_name}: {filter_error}")
                processed.append(company)

        except Exception as company_error:
            print("[ORCHESTRATOR] Company processing failed:", company_error)

            fallback_company = {
                **company,
                "scoring": {
                    "lead_score": 75,
                    "priority": "Medium",
                    "reason": "Fallback lead generated because scoring/classification failed."
                },
                "recommended_pitch": "This organization appears relevant for digital ad-space outreach.",
                "compliance_status": "Pending Review",
                "compliance_notes": ["Fallback compliance status applied."]
            }

            fallback_processed.append(fallback_company)

    if not processed and fallback_processed:
        print("[ORCHESTRATOR] No leads passed hard filters. Using fallback processed leads.")
        processed = fallback_processed

    processed = sorted(
        processed,
        key=lambda item: item.get("scoring", {}).get("lead_score", 75),
        reverse=True,
    )

    final_companies = processed[: request.lead_count]

    leads = [_to_lead(company) for company in final_companies]

    print("[ORCHESTRATOR] Final leads count:", len(leads))

    return LeadResponse(
        region=request.region,
        industries=request.industries,
        campaign_goal=request.campaign_goal,
        database_provider=request.database_provider,
        gpt_model=request.gpt_model,
        total_leads=len(leads),
        leads=leads,
    )