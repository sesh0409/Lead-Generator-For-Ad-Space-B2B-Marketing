import json
from typing import Dict, Any, Optional

from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import settings


client = OpenAI(
    api_key=settings.OPENAI_API_KEY
)


def _get_model(model: Optional[str] = None) -> str:
    return model or settings.OPENAI_MODEL


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=8),
)
def generate_text(
    prompt: str,
    temperature: float = 0.3,
    model: Optional[str] = None,
) -> str:
    response = client.chat.completions.create(
        model=_get_model(model),
        messages=[
            {
                "role": "system",
                "content": (
                    "You are an enterprise lead intelligence assistant for "
                    "Ad Space Monetization. Analyze companies, regions, industries, "
                    "campaign signals, ad-spend potential, sales relevance, "
                    "marketing decision makers, and business outreach fit."
                ),
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
        temperature=temperature,
        max_tokens=1000,
    )

    content = response.choices[0].message.content

    if not content:
        return ""

    return content.strip()


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=8),
)
def generate_json(
    prompt: str,
    temperature: float = 0.2,
    model: Optional[str] = None,
) -> Dict[str, Any]:
    response = client.chat.completions.create(
        model=_get_model(model),
        messages=[
            {
                "role": "system",
                "content": (
                    "You are an enterprise lead scoring, classification, and signal evaluation assistant. "
                    "Return valid JSON only. Do not include markdown. "
                    "Do not include any explanation outside the JSON object."
                ),
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
        temperature=temperature,
        max_tokens=1200,
        response_format={"type": "json_object"},
    )

    content = response.choices[0].message.content

    if not content:
        return {
            "error": "Empty response returned by OpenAI"
        }

    content = content.strip()

    try:
        parsed = json.loads(content)

        if isinstance(parsed, dict):
            return parsed

        return {
            "error": "OpenAI returned JSON but it was not an object",
            "raw_response": parsed,
        }

    except json.JSONDecodeError:
        return {
            "error": "Invalid JSON returned by OpenAI",
            "raw_response": content,
        }