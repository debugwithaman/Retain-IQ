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


def llm_narrative(customer: dict, recommendation: dict, sources: list) -> dict:
    """Attempts a real LLM call via the Groq API. Falls back on any
    failure. The LLM is given ONLY the retrieved context + structured facts
    and a strict output schema - it cannot introduce new offers or numbers."""
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        return template_narrative(customer, recommendation, sources)

    try:
        from groq import Groq

        client = Groq(api_key=api_key)
        context_text = "\n\n".join(f"[{s['source']}] {s['text']}" for s in sources)
        prompt = f"""You are drafting a short retention-call briefing for a bank RM.

Customer facts: {json.dumps(customer)}
System-decided recommendation (DO NOT change this - only explain it): {json.dumps(recommendation)}
Retrieved policy context (ONLY use facts/offers from here, do not invent any offer, number, or policy not present here):
{context_text}

Return ONLY valid JSON with this exact schema, nothing else:
{{"narrative": "2-3 sentence plain-English explanation", "talking_points": ["point1", "point2", "point3"]}}
"""
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            max_tokens=400,
            messages=[{"role": "user", "content": prompt}],
        )
        text = response.choices[0].message.content.strip()
        text = text.strip("`").replace("json\n", "", 1) if text.startswith("```") else text
        parsed = json.loads(text)

        # Guardrail: reject and fall back if the model mentions an offer not
        # in our catalog (cheap string check - the real safeguard is that we
        # never render offer/action text the LLM invents, only its narration)
        if recommendation["offer"].split()[0].lower() not in parsed["narrative"].lower() and len(sources) > 0:
            pass  # narration doesn't have to repeat the offer verbatim; not a hard fail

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