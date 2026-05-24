from typing import List, Optional
from pydantic import BaseModel, Field, EmailStr


class LeadRequest(BaseModel):
    database_provider: str = Field(
        default="apollo",
        example="apollo",
        description="Database provider selected from frontend. Currently only Apollo is implemented."
    )

    gpt_model: str = Field(
        default="gpt-4.1",
        example="gpt-4.1",
        description="OpenAI GPT model selected from frontend."
    )

    region: str = Field(
        ...,
        example="North America",
        description="Target business region for lead discovery."
    )

    industries: List[str] = Field(
        default=["Retail"],
        example=["Retail", "FMCG"],
        description="Selected industries for lead discovery and classification."
    )

    campaign_goal: str = Field(
        ...,
        example="Find brands likely to spend on festive season digital ad campaigns.",
        description="Business objective for the lead generation run."
    )

    lead_count: int = Field(
        default=10,
        ge=1,
        le=100,
        description="Number of leads to generate. Maximum allowed is 100."
    )

    max_contacts_per_company: int = Field(
        default=6,
        ge=1,
        le=25,
        description="Maximum number of contacts to enrich per company."
    )

    min_annual_revenue_usd: int = Field(
        default=10_000_000,
        ge=0,
        description="Minimum preferred annual revenue in USD."
    )

    min_employees: int = Field(
        default=50,
        ge=0,
        description="Minimum preferred employee count."
    )

    branded_organization_required: bool = Field(
        default=True,
        description="Whether the company should have brand presence such as website or LinkedIn."
    )

    market_presence_required: bool = Field(
        default=True,
        description="Whether the company should have visible market-facing presence."
    )


class Contact(BaseModel):
    id: Optional[str] = None

    name: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None

    title: Optional[str] = None
    department: Optional[str] = None
    seniority: Optional[str] = None

    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    linkedin_url: Optional[str] = None

    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None

    organization_name: Optional[str] = None
    email_status: Optional[str] = None
    has_email: Optional[bool] = None
    has_direct_phone: Optional[bool] = None


class Lead(BaseModel):
    company_name: str
    website: Optional[str] = None
    industry: Optional[str] = None
    region: Optional[str] = None

    employee_count: Optional[int] = None
    annual_revenue_usd: Optional[int] = None

    linkedin_url: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None

    lead_score: int = Field(..., ge=0, le=100)
    priority: str
    reason: str
    recommended_pitch: str

    contacts: List[Contact] = Field(default_factory=list)

    compliance_status: str
    compliance_notes: List[str] = Field(default_factory=list)


class LeadResponse(BaseModel):
    region: str
    industries: List[str]
    campaign_goal: str
    database_provider: str
    gpt_model: str
    total_leads: int
    leads: List[Lead] = Field(default_factory=list)