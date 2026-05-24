from typing import Any, Dict, List, Optional

import httpx

from app.core.config import settings


class ApolloClient:
    def __init__(self):
        self.base_url = settings.APOLLO_BASE_URL.rstrip("/")
        self.api_key = settings.APOLLO_API_KEY

        self.headers = {
            "Content-Type": "application/json",
            "Cache-Control": "no-cache",
            "X-Api-Key": self.api_key,
        }

    async def _post(self, endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        url = f"{self.base_url}/{endpoint.lstrip('/')}"

        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(url, headers=self.headers, json=payload)

        if response.status_code >= 400:
            raise RuntimeError(
                f"Apollo API error {response.status_code} at {endpoint}: {response.text}"
            )

        return response.json()

    async def _post_with_fallbacks(
        self,
        endpoints: List[str],
        payload: Dict[str, Any],
    ) -> Dict[str, Any]:
        last_error = None

        for endpoint in endpoints:
            try:
                print(f"[APOLLO] Trying endpoint: {endpoint}")
                data = await self._post(endpoint, payload)
                print(f"[APOLLO] Success endpoint: {endpoint}")
                print(f"[APOLLO] Response keys: {list(data.keys())}")
                return data
            except Exception as error:
                last_error = error
                print(f"[APOLLO] Failed endpoint: {endpoint}")
                print(f"[APOLLO] Error: {str(error)}")

        raise RuntimeError(f"All Apollo endpoints failed. Last error: {last_error}")

    async def search_companies(
        self,
        region: str,
        industry: str,
        max_companies: int = 10,
    ) -> List[Dict[str, Any]]:
        payload = {
            "q_organization_locations": [region],
            "q_organization_keyword_tags": [industry],
            "page": 1,
            "per_page": max_companies,
        }

        data = await self._post_with_fallbacks(
            endpoints=[
                "/mixed_companies/search",
                "/organizations/search",
            ],
            payload=payload,
        )

        organizations = (
            data.get("organizations")
            or data.get("accounts")
            or data.get("companies")
            or data.get("results")
            or []
        )

        print(
            f"[APOLLO] Company Search | Region={region} | Industry={industry} | Returned={len(organizations)}"
        )

        companies: List[Dict[str, Any]] = []

        for company in organizations:
            if not isinstance(company, dict):
                continue

            companies.append(
                {
                    "id": company.get("id"),
                    "name": company.get("name"),
                    "website": (
                        company.get("website_url")
                        or company.get("website")
                        or company.get("domain")
                    ),
                    "industry": (
                        company.get("industry")
                        or company.get("organization_industry")
                        or industry
                    ),
                    "region": region,
                    "employee_count": (
                        company.get("estimated_num_employees")
                        or company.get("employee_count")
                        or company.get("num_employees")
                    ),
                    "annual_revenue_usd": self._extract_revenue(company),
                    "linkedin_url": (
                        company.get("linkedin_url")
                        or company.get("linkedin")
                        or company.get("linkedin_profile_url")
                    ),
                    "city": company.get("city"),
                    "state": company.get("state"),
                    "country": company.get("country"),
                    "keywords": company.get("keywords") or [],
                    "raw": company,
                }
            )

        return companies

    async def search_contacts(
        self,
        company_name: str,
        region: str,
        max_contacts: int = 10,
    ) -> List[Dict[str, Any]]:
        payload = {
            "q_organization_name": company_name,
            "q_person_locations": [region],
            "person_titles": [
                "Chief Marketing Officer",
                "CMO",
                "Head of Marketing",
                "Marketing Director",
                "VP Marketing",
                "Brand Manager",
                "Growth Manager",
                "Growth Lead",
                "Digital Marketing Manager",
                "Performance Marketing Manager",
                "Demand Generation Manager",
                "Media Manager",
                "Advertising Manager",
                "Campaign Manager",
                "Partnerships Manager",
            ],
            "page": 1,
            "per_page": max_contacts,
        }

        data = await self._post_with_fallbacks(
            endpoints=[
                "/mixed_people/api_search",
                "/people/search",
            ],
            payload=payload,
        )

        people = (
            data.get("people")
            or data.get("contacts")
            or data.get("persons")
            or data.get("results")
            or []
        )

        print(
            f"[APOLLO] Contact Search | Company={company_name} | Region={region} | Returned={len(people)}"
        )

        if people:
            print("[APOLLO] First person keys:", list(people[0].keys()))
            print("[APOLLO] First person sample:", people[0])

        contacts: List[Dict[str, Any]] = []

        for person in people:
            if not isinstance(person, dict):
                continue

            organization = person.get("organization") or {}
            person_id = person.get("id")

            enriched_person: Dict[str, Any] = {}

            if person_id:
                enriched_response = await self.enrich_person(person_id)

                enriched_person = (
                    enriched_response.get("person")
                    or enriched_response.get("contact")
                    or enriched_response.get("people")
                    or enriched_response
                    or {}
                )

                if isinstance(enriched_person, list):
                    enriched_person = enriched_person[0] if enriched_person else {}

            first_name = (
                enriched_person.get("first_name")
                or person.get("first_name")
                or ""
            )

            last_name = (
                enriched_person.get("last_name")
                or enriched_person.get("last_name_obfuscated")
                or person.get("last_name")
                or person.get("last_name_obfuscated")
                or ""
            )

            contact = {
                "id": person_id,
                "name": (
                    self._extract_name(enriched_person)
                    or self._extract_name(person)
                ),
                "first_name": first_name,
                "last_name": last_name,
                "title": (
                    self._extract_title(enriched_person)
                    or self._extract_title(person)
                ),
                "email": (
                    self._extract_email(enriched_person)
                    or self._extract_email(person)
                ),
                "phone": (
                    self._extract_phone(enriched_person)
                    or self._extract_phone(person)
                ),
                "linkedin_url": (
                    self._extract_linkedin(enriched_person)
                    or self._extract_linkedin(person)
                ),
                "organization_name": (
                    self._extract_organization_name(enriched_person)
                    or organization.get("name")
                    or person.get("organization_name")
                    or company_name
                ),
                "city": enriched_person.get("city") or person.get("city"),
                "state": enriched_person.get("state") or person.get("state"),
                "country": enriched_person.get("country") or person.get("country"),
                "department": (
                    enriched_person.get("department")
                    or person.get("department")
                    or person.get("department_name")
                ),
                "seniority": (
                    enriched_person.get("seniority")
                    or person.get("seniority")
                    or person.get("seniority_level")
                ),
                "email_status": (
                    enriched_person.get("email_status")
                    or person.get("email_status")
                ),
                "has_email": (
                    enriched_person.get("has_email")
                    or person.get("has_email")
                ),
                "has_direct_phone": (
                    enriched_person.get("has_direct_phone")
                    or person.get("has_direct_phone")
                ),
                "raw": enriched_person or person,
            }

            contacts.append(contact)

        return contacts

    async def enrich_person(self, person_id: str) -> Dict[str, Any]:
        payload_options = [
            {"id": person_id},
            {"person_id": person_id},
        ]

        endpoints = [
            "/people/match",
            "/people/enrich",
        ]

        for payload in payload_options:
            try:
                data = await self._post_with_fallbacks(
                    endpoints=endpoints,
                    payload=payload,
                )

                print(f"[APOLLO] Person Enrichment Success | Person ID={person_id}")
                print(f"[APOLLO] Enrichment response keys: {list(data.keys())}")

                return data

            except Exception as error:
                print(
                    f"[APOLLO] Person enrichment attempt failed | Person ID={person_id} | Payload={payload}"
                )
                print(f"[APOLLO] Enrichment error: {error}")

        return {}

    def _extract_name(self, person: Dict[str, Any]) -> Optional[str]:
        if not isinstance(person, dict):
            return None

        first_name = person.get("first_name") or ""

        last_name = (
            person.get("last_name")
            or person.get("last_name_obfuscated")
            or ""
        )

        full_name = (
            person.get("name")
            or person.get("full_name")
            or person.get("person_name")
            or f"{first_name} {last_name}".strip()
        )

        return full_name or None

    def _extract_title(self, person: Dict[str, Any]) -> Optional[str]:
        if not isinstance(person, dict):
            return None

        return (
            person.get("title")
            or person.get("headline")
            or person.get("job_title")
            or person.get("seniority")
        )

    def _extract_email(self, person: Dict[str, Any]) -> Optional[str]:
        if not isinstance(person, dict):
            return None

        possible_email_fields = [
            person.get("email"),
            person.get("email_address"),
            person.get("work_email"),
            person.get("personal_email"),
            person.get("primary_email"),
        ]

        for email in possible_email_fields:
            if email and isinstance(email, str):
                if email.lower() not in ["unavailable", "not_found", "none"]:
                    return email

        emails = person.get("emails") or person.get("email_addresses") or []

        if isinstance(emails, list):
            for email_item in emails:
                if isinstance(email_item, dict):
                    email_value = (
                        email_item.get("email")
                        or email_item.get("address")
                        or email_item.get("value")
                    )
                    if email_value:
                        return email_value

                if isinstance(email_item, str):
                    return email_item

        return None

    def _extract_phone(self, person: Dict[str, Any]) -> Optional[str]:
        if not isinstance(person, dict):
            return None

        possible_phone_fields = [
            person.get("sanitized_phone"),
            person.get("phone"),
            person.get("phone_number"),
            person.get("direct_phone"),
            person.get("personal_phone"),
            person.get("mobile_phone"),
            person.get("mobile_number"),
            person.get("corporate_phone"),
            person.get("work_phone"),
            person.get("account_phone"),
            person.get("organization_phone"),
        ]

        for phone in possible_phone_fields:
            if phone and isinstance(phone, str):
                return phone

        phone_numbers = (
            person.get("phone_numbers")
            or person.get("phones")
            or person.get("contact_phone_numbers")
            or []
        )

        if isinstance(phone_numbers, list):
            for phone_item in phone_numbers:
                if isinstance(phone_item, dict):
                    phone_value = (
                        phone_item.get("sanitized_number")
                        or phone_item.get("raw_number")
                        or phone_item.get("number")
                        or phone_item.get("value")
                        or phone_item.get("phone")
                    )

                    if phone_value and isinstance(phone_value, str):
                        return phone_value

                if isinstance(phone_item, str):
                    return phone_item

        return None

    def _extract_linkedin(self, person: Dict[str, Any]) -> Optional[str]:
        if not isinstance(person, dict):
            return None

        return (
            person.get("linkedin_url")
            or person.get("linkedin_profile_url")
            or person.get("linkedin")
            or person.get("linkedin_handle")
        )

    def _extract_organization_name(self, person: Dict[str, Any]) -> Optional[str]:
        if not isinstance(person, dict):
            return None

        organization = person.get("organization") or {}

        if isinstance(organization, dict):
            return organization.get("name")

        return person.get("organization_name") or person.get("company_name")

    def _extract_revenue(self, company: Dict[str, Any]) -> Optional[int]:
        revenue_fields = [
            company.get("annual_revenue"),
            company.get("estimated_annual_revenue"),
            company.get("organization_revenue"),
            company.get("revenue"),
        ]

        for value in revenue_fields:
            parsed = self._to_int(value)

            if parsed is not None:
                return parsed

        return None

    def _to_int(self, value: Any) -> Optional[int]:
        if value is None:
            return None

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

            try:
                return int(float(cleaned))
            except ValueError:
                return None

        return None


apollo_client = ApolloClient()