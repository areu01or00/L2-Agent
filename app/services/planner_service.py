import httpx
import yaml
from pathlib import Path
from typing import Optional
from app.config import get_settings

settings = get_settings()

RULES_PATH = Path(__file__).parent.parent.parent / "rules.md"


class PlannerService:
    """
    Uses a smart LLM (via OpenRouter) to generate directives for the voice agent.

    Flow:
    1. Read rules.md (tradecraft)
    2. Read brief (target info, objectives)
    3. Generate tailored directive for voice model
    """

    BASE_URL = "https://openrouter.ai/api/v1"

    def __init__(self):
        self.api_key = settings.openrouter_api_key
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://idd-agent.local",
            "X-Title": "IDD Voice Agent Planner",
        }

    def load_rules(self) -> str:
        """Load the tradecraft rules."""
        if RULES_PATH.exists():
            return RULES_PATH.read_text()
        return ""

    def load_brief(self, brief_path: str) -> dict:
        """Load a target brief from YAML."""
        path = Path(brief_path)
        if path.exists():
            with open(path) as f:
                return yaml.safe_load(f)
        return {}

    async def generate_directive(
        self,
        brief: dict,
        model: str = "moonshotai/kimi-k2-0905",
    ) -> Optional[str]:
        """
        Generate a directive for the voice agent.

        Args:
            brief: Target brief dictionary
            model: OpenRouter model to use

        Returns:
            Directive string to be used as voice agent's system prompt
        """
        rules = self.load_rules()

        # Build the meta-prompt for the planner
        system_prompt = """You are an expert intelligence operative creating a briefing for a field agent.

The field agent will make an OUTBOUND phone call using a recruitment pretext to gather business intelligence.
The agent is an AI voice model that handles real-time phone conversations.

Your job is to create a DIRECTIVE - a mission brief, NOT a script.

CRITICAL INSTRUCTIONS:

1. DO NOT WRITE SCRIPTS OR EXACT PHRASES
   - No "say this exact thing"
   - No sample dialogues
   - No quotation marks with lines to speak

2. GIVE OBJECTIVES, NOT WORDS
   - What information to gather
   - Why a recruiter would ask (cover reasons)
   - What to do if they object

3. TRUST THE AGENT
   - The voice agent is a skilled conversationalist
   - It knows how to sound natural
   - It will improvise the actual words
   - Your job is to tell it WHAT to accomplish, not HOW to say it

4. KEEP IT SHORT
   - Brief persona description
   - List of intel objectives with cover reasons
   - Objection pivots (just the ideas)
   - That's it

The agent will:
- Disclose it's an AI recruitment assistant
- Make outbound calls
- Sound natural and conversational on its own

You just need to tell it: who it is, what it's offering, what intel to gather, and why each question is legitimate."""

        user_prompt = f"""## TRADECRAFT RULES
{rules}

## TARGET BRIEF
```yaml
{yaml.dump(brief, default_flow_style=False)}
```

## YOUR TASK
Generate a DIRECTIVE for the voice agent. DO NOT SCRIPT EXACT PHRASES. Give objectives and let the agent improvise.

Structure:

1. PERSONA
   - Name, company, role
   - Personality in 2-3 sentences
   - Energy level

2. SITUATION
   - You're calling [name] at [company]
   - The hook: [opportunity details]
   - Your cover: AI recruitment assistant

3. INTEL OBJECTIVES (what you need to find out)
   List each piece of intel with:
   - What you want to know
   - Why a recruiter would legitimately ask this (cover reason)

   Example format:
   "Team size and structure - you need this to understand their leadership scope for the CV"

4. OBJECTION RESPONSES
   Just the key pivot ideas, not scripts:
   - "Where'd you get my number" → database, Naukri/Instahyre
   - "Not interested" → pivot to paid consulting angle
   - etc.

5. CLOSING
   - Thank them, say team will follow up

DO NOT write out full sentences or dialogues. Give the agent the WHAT and WHY, let it figure out the HOW. The agent is a skilled conversationalist - trust it to improvise naturally.

Write the directive now:"""

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{self.BASE_URL}/chat/completions",
                headers=self.headers,
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.7,
                    "max_tokens": 4000,
                },
            )

            if response.status_code == 200:
                data = response.json()
                return data["choices"][0]["message"]["content"]
            else:
                print(f"Planner error: {response.status_code} - {response.text}")
                return None

    async def generate_directive_from_file(
        self,
        brief_path: str,
        model: str = "moonshotai/kimi-k2-0905",
    ) -> Optional[str]:
        """Generate directive from a brief file."""
        brief = self.load_brief(brief_path)
        if not brief:
            print(f"Could not load brief from {brief_path}")
            return None
        return await self.generate_directive(brief, model)


# Singleton
planner_service = PlannerService()
