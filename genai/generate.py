"""
GenAI narrative layer.

Takes the rule engine's deterministic output + RAG-retrieved policy text and
produces RM-facing narrative copy. This layer NEVER decides the action or
offer - it only explains/narrates what rules.py already decided, using
retrieved context so it can't invent policy that doesn't exist.

If no LLM API key is configured, or the call fails/times out, this falls
back to a template-based narrative built directly from the rule engine
output + retrieved snippet. The recommendation screen must never break
just because the LLM is unavailable - this is deliberate, not a corner cut.
"""

import os
import sys
import json

sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from rag.retrieve import retrieve  # noqa: E402


def build_retrieval_query(customer: dict, recommendation: dict) -> str:
    return (
        f"{recommendation['risk_tier']} risk customer, {recommendation['reason_category']} "
        f"segment {customer.get('segment', '')} recommended action {recommendation['action']} "
        f"offer {recommendation['offer']}"
    )


def template_narrative(customer: dict, recommendation: dict, sources: list) -> dict:
    """Deterministic fallback - no LLM required, always available."""
    top_reason = customer.get("top_reason_description", "elevated churn risk")
    src = sources[0] if sources else None
    narrative = (
        f"{customer.get('name', customer.get('customer_id'))} is flagged "
        f"{recommendation['risk_tier']} risk, primarily due to {top_reason.lower()}. "
        f"Per policy, the recommended step is: {recommendation['action']} "
        f"(priority {recommendation['priority']}), with offer: {recommendation['offer']}."
    )
    talking_points = [
        f"Open by acknowledging the relationship - do not lead with the offer.",
        f"Reference: {top_reason}.",
        f"If applicable, resolve any open complaints before discussing {recommendation['offer']}.",
    ]
    return {
        "narrative": narrative,
        "talking_points": talking_points,
        "source": {"doc": src["source"], "title": src["title"]} if src else None,
        "generated_by": "template_fallback",
    }


import os
import json
import re

def llm_narrative(customer: dict, recommendation: dict, sources: list) -> dict:
    """Attempts a real LLM call via the Groq API. Falls back on any failure."""
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        return template_narrative(customer, recommendation, sources)

    try:
        from groq import Groq

        client = Groq(api_key=api_key)
        context_text = "\n\n".join(f"[{s['source']}] {s['text']}" for s in sources)

        # Simplified prompt explicitly providing JSON structure
        user_prompt = f"""Customer facts: {json.dumps(customer)}
Recommendation: {json.dumps(recommendation)}
Context: {context_text}

Provide the response matching this schema:
{{
  "narrative": "2-3 sentence explanation",
  "talking_points": ["point 1", "point 2", "point 3"]
}}"""

        response = client.chat.completions.create(
            # Using standard Groq model name
            model="openai/gpt-oss-20b", 
            temperature=0.1,
            max_tokens=400,
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": "You are a helpful banking assistant. You must respond strictly with a valid json object."
                },
                {"role": "user", "content": user_prompt},
            ],
        )

        raw_content = response.choices[0].message.content or ""
        parsed = json.loads(raw_content)

        src = sources[0] if sources else None
        return {
            "narrative": parsed["narrative"],
            "talking_points": parsed["talking_points"],
            "source": {"doc": src["source"], "title": src["title"]} if src else None,
            "generated_by": "llm",
        }
    except Exception as e:
        fallback = template_narrative(customer, recommendation, sources)
        fallback["llm_error"] = str(e)
        return fallback


def generate_recommendation_narrative(customer: dict, recommendation: dict) -> dict:
    query = build_retrieval_query(customer, recommendation)
    sources = retrieve(query, top_k=2)
    return llm_narrative(customer, recommendation, sources)


if __name__ == "__main__":
    demo_customer = {
        "customer_id": "C10245",
        "name": "Demo Customer",
        "segment": "Frustrated / Service-Impacted",
        "top_reason_description": "3 unresolved complaints filed in the last 90 days",
    }
    demo_recommendation = {
        "risk_tier": "HIGH",
        "reason_category": "complaints",
        "action": "Escalate and resolve open complaints (SLA 48h), then RM follow-up",
        "priority": 1,
        "offer": "3-month account maintenance fee waiver",
    }
    result = generate_recommendation_narrative(demo_customer, demo_recommendation)
    print(json.dumps(result, indent=2))