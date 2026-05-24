from typing import Dict, Any, List


def _safe_score(value, default: int = 0) -> int:
    try:
        if value is None:
            return default

        return int(value)

    except Exception:
        return default


def _has_valid_contact(contact: Dict[str, Any]) -> bool:
    return bool(
        contact.get("email")
        or contact.get("linkedin_url")
        or contact.get("phone")
    )


def run_compliance_checks(company: Dict[str, Any], request) -> Dict[str, Any]:
    """
    Compliance Agent.

    This agent does not block or delete leads.
    It only labels whether a lead is ready for marketing review,
    needs review, or should be handled carefully.
    """

    notes: List[str] = []
    risk_flags: List[str] = []

    contacts = company.get("contacts") or []
    scoring = company.get("scoring") or {}
    classification = company.get("classification") or {}
    signals = company.get("signals") or {}

    lead_score = _safe_score(scoring.get("lead_score"), default=0)

    valid_contact_count = 0
    valid_email_count = 0
    valid_linkedin_count = 0
    valid_phone_count = 0

    for contact in contacts:
        if _has_valid_contact(contact):
            valid_contact_count += 1

        if contact.get("email"):
            valid_email_count += 1

        if contact.get("linkedin_url"):
            valid_linkedin_count += 1

        if contact.get("phone"):
            valid_phone_count += 1

    if not contacts:
        notes.append("No marketing-relevant contact found from Apollo.")
        risk_flags.append("NO_CONTACTS")

    if contacts and valid_contact_count == 0:
        notes.append("Contacts were found, but no email, LinkedIn, or phone details are available.")
        risk_flags.append("NO_REACHABLE_CONTACT_DETAILS")

    if valid_email_count == 0:
        notes.append("No verified email available from Apollo response.")

    if valid_linkedin_count == 0:
        notes.append("No LinkedIn profile available for selected contacts.")

    if classification.get("industry_match") is False:
        notes.append("Industry classification does not strongly match selected filters.")
        risk_flags.append("INDUSTRY_MISMATCH")

    if classification.get("region_match") is False:
        notes.append("Region classification does not strongly match selected filters.")
        risk_flags.append("REGION_MISMATCH")

    if classification.get("is_branded_organization") is False:
        notes.append("Company does not appear to have strong branded organization signals.")
        risk_flags.append("WEAK_BRAND_SIGNAL")

    if classification.get("market_presence_level") in ["Low", "Unknown"]:
        notes.append("Market presence is weak or unknown.")
        risk_flags.append("WEAK_MARKET_PRESENCE")

    if signals.get("overall_signal_strength") in ["Low", "Unknown"]:
        notes.append("Campaign intent signal is weak or unknown.")

    if lead_score < 30:
        notes.append("Lead score is very low and should not be prioritized.")
        risk_flags.append("LOW_SCORE")

    elif lead_score < 60:
        notes.append("Lead score is moderate or low. Manual validation is recommended.")
        risk_flags.append("MANUAL_REVIEW_RECOMMENDED")

    if request.branded_organization_required and classification.get("is_branded_organization") is False:
        risk_flags.append("BRAND_REQUIRED_BUT_NOT_CONFIRMED")

    if request.market_presence_required and classification.get("market_presence_level") in ["Low", "Unknown"]:
        risk_flags.append("MARKET_PRESENCE_REQUIRED_BUT_WEAK")

    if not notes:
        status = "Approved for Marketing Review"
        notes.append("Lead passed basic qualification, contactability, classification, and outreach readiness checks.")

    elif lead_score >= 70 and valid_contact_count > 0:
        status = "Approved with Review Notes"

    else:
        status = "Needs Review"

    company["compliance_status"] = status
    company["compliance_notes"] = notes
    company["compliance_metadata"] = {
        "agent": "Compliance Agent",
        "valid_contact_count": valid_contact_count,
        "valid_email_count": valid_email_count,
        "valid_linkedin_count": valid_linkedin_count,
        "valid_phone_count": valid_phone_count,
        "risk_flags": list(set(risk_flags)),
        "outreach_policy_note": (
            "Use only business contact information returned by approved data providers. "
            "Respect unsubscribe, opt-out, and regional data privacy requirements before outreach."
        ),
    }

    return company