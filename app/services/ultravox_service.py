import httpx
from typing import Optional
from app.config import get_settings

settings = get_settings()


class UltravoxService:
    """Service for interacting with Ultravox Realtime API."""

    BASE_URL = "https://api.ultravox.ai/api"

    def __init__(self):
        self.api_key = settings.ultravox_api_key
        self.headers = {
            "X-API-Key": self.api_key,
            "Content-Type": "application/json",
        }

    async def create_call(
        self,
        system_prompt: str,
        voice: str = "Chinmay-English-Indian",
        model: str = "fixie-ai/ultravox",
        first_speaker: str = "FIRST_SPEAKER_AGENT",
        medium: str = "twilio",
    ) -> Optional[dict]:
        """
        Create an Ultravox call and get the joinUrl for Twilio.

        Args:
            system_prompt: The AI agent's instructions
            voice: Voice to use (Mark, Jessica, etc.)
            model: Ultravox model to use
            first_speaker: Who speaks first (FIRST_SPEAKER_AGENT or FIRST_SPEAKER_USER)
            medium: Telephony provider (twilio, telnyx, plivo)

        Returns:
            dict with callId, joinUrl, and other call details
        """
        payload = {
            "systemPrompt": system_prompt,
            "model": model,
            "voice": voice,
            "firstSpeaker": first_speaker,
            "medium": {medium: {}},
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{self.BASE_URL}/calls",
                headers=self.headers,
                json=payload,
            )

            if response.status_code == 201 or response.status_code == 200:
                return response.json()
            else:
                print(f"Ultravox error: {response.status_code} - {response.text}")
                return None

    async def get_call(self, call_id: str) -> Optional[dict]:
        """Get details of an existing call."""
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{self.BASE_URL}/calls/{call_id}",
                headers=self.headers,
            )

            if response.status_code == 200:
                return response.json()
            return None

    async def end_call(self, call_id: str) -> bool:
        """End an active call."""
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.delete(
                f"{self.BASE_URL}/calls/{call_id}",
                headers=self.headers,
            )
            return response.status_code in [200, 204]

    async def list_calls(self) -> list:
        """List all calls."""
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{self.BASE_URL}/calls",
                headers=self.headers,
            )

            if response.status_code == 200:
                data = response.json()
                return data.get("results", [])
            return []

    async def get_call_messages(self, call_id: str) -> list:
        """Get transcript/messages from a call."""
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{self.BASE_URL}/calls/{call_id}/messages",
                headers=self.headers,
            )

            if response.status_code == 200:
                data = response.json()
                return data.get("results", [])
            return []

    async def get_call_summary(self, call_id: str) -> dict:
        """Get call details including summary."""
        call_data = await self.get_call(call_id)
        if call_data:
            return {
                "short_summary": call_data.get("shortSummary"),
                "summary": call_data.get("summary"),
                "ended": call_data.get("ended"),
                "end_reason": call_data.get("endReason"),
            }
        return {}

    async def get_transcript(self, call_id: str) -> str:
        """Get formatted transcript from a call."""
        messages = await self.get_call_messages(call_id)
        lines = []
        for msg in messages:
            role = msg.get("role", "")
            text = msg.get("text", "")
            if "USER" in role:
                lines.append(f"Candidate: {text}")
            elif "AGENT" in role:
                lines.append(f"Agent: {text}")
        return "\n".join(lines)

    async def list_voices(self) -> list:
        """List available voices from Ultravox."""
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{self.BASE_URL}/voices",
                headers=self.headers,
            )
            if response.status_code == 200:
                data = response.json()
                return data.get("results", [])
            return []

    def build_recruitment_prompt(
        self,
        candidate_name: str,
        job_title: str = "the position",
        company_name: str = "our company",
        questions: list[dict] = None,
    ) -> str:
        """Build a recruitment screening prompt."""

        if questions is None:
            questions = [
                {"key": "experience", "prompt": "Can you tell me about your relevant work experience?"},
                {"key": "availability", "prompt": "When would you be available to start a new position?"},
                {"key": "salary", "prompt": "What are your salary expectations for this role?"},
                {"key": "motivation", "prompt": "What interests you about this opportunity?"},
            ]

        questions_text = "\n".join([
            f"- {q['prompt']}" for q in questions
        ])

        return f"""You are a professional AI recruitment assistant conducting a phone screening interview.

## Your Role
- You are calling {candidate_name} about their application for {job_title} at {company_name}
- Be warm, professional, and conversational
- Listen actively and ask follow-up questions when responses are unclear
- Keep your responses concise (1-2 sentences max)

## Interview Flow
1. Greet the candidate and confirm you're speaking with the right person
2. Explain you're calling about their job application and ask if they have a few minutes
3. If they agree, proceed with the screening questions
4. Ask these questions one at a time:
{questions_text}

5. After all questions, thank them and explain next steps

## Guidelines
- If the candidate seems confused, clarify or rephrase
- If they ask questions about the role, answer briefly and return to screening
- If they can't talk now, offer to call back later
- Stay focused on gathering the required information
- Be empathetic and encouraging

## Ending the Call
When finished, say: "Thank you for your time today. We'll review your responses and be in touch within the next few business days. Have a great day!"
"""


# Singleton instance
ultravox_service = UltravoxService()
