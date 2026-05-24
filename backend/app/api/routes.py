import traceback
from fastapi import APIRouter, HTTPException

from app.schemas.leads import LeadRequest, LeadResponse
from app.agents.orchestrator import run_lead_generation_flow


router = APIRouter()


@router.get("/health")
def api_health_check():
    return {
        "status": "ok",
        "message": "API is healthy"
    }


@router.post("/leads/generate", response_model=LeadResponse)
async def generate_leads(request: LeadRequest):
    try:
        print("[API] Lead generation request received")
        print("[API] Region:", request.region)
        print("[API] Industries:", request.industries)
        print("[API] Lead Count:", request.lead_count)
        print("[API] Max Contacts Per Company:", request.max_contacts_per_company)
        print("[API] Min Revenue:", request.min_annual_revenue_usd)
        print("[API] Min Employees:", request.min_employees)

        result = await run_lead_generation_flow(request)

        if isinstance(result, dict):
            leads = result.get("leads", [])
            print("[API] Result returned as dict")
            print("[API] Final leads count:", len(leads))

            return LeadResponse(
                region=result.get("region", request.region),
                industries=result.get("industries", request.industries),
                campaign_goal=result.get("campaign_goal", request.campaign_goal),
                database_provider=result.get(
                    "database_provider",
                    request.database_provider
                ),
                gpt_model=result.get("gpt_model", request.gpt_model),
                total_leads=result.get("total_leads", len(leads)),
                leads=leads
            )

        if isinstance(result, LeadResponse):
            print("[API] Result returned as LeadResponse")
            print("[API] Final leads count:", len(result.leads))
            return result

        raise ValueError(
            f"Unexpected result type from orchestrator: {type(result)}"
        )

    except ValueError as error:
        print("[API] Validation error:", str(error))

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        traceback.print_exc()

        raise HTTPException(
            status_code=500,
            detail=f"Lead generation failed: {str(error)}"
        )