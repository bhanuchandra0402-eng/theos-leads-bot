"""Turns raw WhatsApp message text into structured lead facts using Claude.
Deliberately conservative: any ambiguity comes back as needs_review=True
rather than a guessed value, per the 'skip uncertain matches' requirement.
"""
import json

import anthropic

from .config import settings

_EXTRACTION_PROMPT = """You are extracting structured lead data for an \
interior design company (Theos) from a single WhatsApp message. The \
company's convention: a new lead is a message where they greet a client \
by name ("Hello <name> garu") and the client has shared a floor plan.

Message text:
---
{message_text}
---

Decide:
- is_new_lead: true only if this message itself shows the greeting+floor-plan \
pattern, or clearly confirms a new client relationship starting. If it's \
just small talk, a follow-up, or ambiguous, set this false.
- client_name: the client's name if clearly stated, else null.
- confirmed_commitment: true only if this message contains an explicit \
confirmed date, time, AND place for a meeting/site visit/delivery. All \
three must be present and explicit — do not infer any of them.
- commitment_date, commitment_time, commitment_place: fill only if \
confirmed_commitment is true and the value is stated explicitly; otherwise \
null.
- needs_review: true if anything above is ambiguous, partial, or you are \
not confident — err toward true.
- reasoning: one short sentence.

Reply with ONLY a JSON object, no other text, matching this exact shape:
{{"is_new_lead": bool, "client_name": str|null, "confirmed_commitment": bool, \
"commitment_date": str|null, "commitment_time": str|null, \
"commitment_place": str|null, "needs_review": bool, "reasoning": str}}
"""


def extract_lead_facts(message_text: str) -> dict:
    if not settings.anthropic_api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set — see SETUP.md step 3.")

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    resp = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=400,
        messages=[
            {
                "role": "user",
                "content": _EXTRACTION_PROMPT.format(message_text=message_text),
            }
        ],
    )
    raw = resp.content[0].text.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # Fail safe: treat unparseable output as "needs review", never as
        # a silently dropped or guessed lead.
        return {
            "is_new_lead": False,
            "client_name": None,
            "confirmed_commitment": False,
            "commitment_date": None,
            "commitment_time": None,
            "commitment_place": None,
            "needs_review": True,
            "reasoning": f"Model output was not valid JSON: {raw[:200]!r}",
        }
