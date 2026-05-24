from typing import Dict, Any, List

from app.services.apollo_client import apollo_client


TARGET_MARKETING_TITLES = [
    "Chief Marketing Officer",
    "CMO",
    "Head of Marketing",
    "Marketing Director",
    "Brand Manager",
    "Growth Manager",
    "Digital Marketing Manager",
    "Performance Marketing Manager",
    "Media Manager",
    "Partnerships Manager",
    "Marketing Lead",
    "Advertising Manager",
    "Campaign Manager",
    "VP Marketing",
    "Growth Lead",
    "Demand Generation Manager",
    "Digital Strategy Manager",
    "Customer Acquisition Manager",
]


def _normalize(text: str) -> str:
    return (text or "").strip().lower()


def _is_relevant_marketing_contact(contact: Dict[str, Any]) -> bool:
    """
    Filters only ad-sales relevant marketing contacts.
    """

    title = _normalize(contact.get("title"))

    if not title:
        return False

    return any(
        keyword.lower() in title
        for keyword in TARGET_MARKETING_TITLES
    )


def _deduplicate_contacts(
    contacts: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """
    Removes duplicate contacts using email, linkedin, or name.
    """

    unique = {}
    final_contacts = []

    for contact in contacts:
        key = (
            contact.get("email")
            or contact.get("linkedin_url")
            or contact.get("id")
            or contact.get("name")
        )

        if not key:
            continue

        normalized_key = str(key).strip().lower()

        if normalized_key in unique:
            continue

        unique[normalized_key] = True
        final_contacts.append(contact)

    return final_contacts


async def enrich_contacts_for_company(
    company: Dict[str, Any],
    region: str,
    max_contacts: int,
) -> List[Dict[str, Any]]:
    """
    Fetches and enriches marketing contacts dynamically from Apollo.
    """

    company_name = company.get("name")

    if not company_name:
        return []

    contacts = await apollo_client.search_contacts(
        company_name=company_name,
        region=region,
        max_contacts=max_contacts * 2,
    )

    if not contacts:
        return []

    relevant_contacts = []

    for contact in contacts:
        if _is_relevant_marketing_contact(contact):
            relevant_contacts.append(
                {
                    "id": contact.get("id"),
                    "name": contact.get("name"),
                    "title": contact.get("title"),
                    "email": contact.get("email"),
                    "linkedin_url": contact.get("linkedin_url"),
                    "phone": contact.get("phone"),
                    "city": contact.get("city"),
                    "state": contact.get("state"),
                    "country": contact.get("country"),
                }
            )

    relevant_contacts = _deduplicate_contacts(relevant_contacts)

    return relevant_contacts[:max_contacts]


async def attach_contacts_to_companies(
    companies: List[Dict[str, Any]],
    region: str,
    max_contacts_per_company: int,
) -> List[Dict[str, Any]]:
    """
    Attaches enriched marketing contacts to each company.
    """

    enriched_companies = []

    for company in companies:
        contacts = await enrich_contacts_for_company(
            company=company,
            region=region,
            max_contacts=max_contacts_per_company,
        )

        company["contacts"] = contacts

        company["contact_summary"] = {
            "total_contacts_found": len(contacts),
            "marketing_contacts_found": len(contacts),
            "contact_source": "Apollo.io",
        }

        enriched_companies.append(company)

    return enriched_companies