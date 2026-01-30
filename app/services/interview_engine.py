import yaml
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field


@dataclass
class Question:
    key: str
    prompt: str
    extract: list[str] = field(default_factory=list)
    follow_up: Optional[str] = None


@dataclass
class InterviewFlow:
    name: str
    greeting: str
    questions: list[Question]
    closing: str
    settings: dict = field(default_factory=dict)


class InterviewEngine:
    def __init__(self, flows_dir: str = "flows"):
        self.flows_dir = Path(flows_dir)
        self.flows: dict[str, InterviewFlow] = {}
        self._load_flows()

    def _load_flows(self):
        """Load all YAML flow configurations."""
        if not self.flows_dir.exists():
            return

        for flow_file in self.flows_dir.glob("*.yaml"):
            flow = self._parse_flow(flow_file)
            if flow:
                self.flows[flow.name] = flow

    def _parse_flow(self, path: Path) -> Optional[InterviewFlow]:
        """Parse a single flow YAML file."""
        try:
            with open(path, "r") as f:
                data = yaml.safe_load(f)

            questions = []
            for q in data.get("questions", []):
                questions.append(
                    Question(
                        key=q["key"],
                        prompt=q["prompt"],
                        extract=q.get("extract", []),
                        follow_up=q.get("follow_up"),
                    )
                )

            return InterviewFlow(
                name=data["name"],
                greeting=data["greeting"],
                questions=questions,
                closing=data["closing"],
                settings=data.get("settings", {}),
            )
        except Exception as e:
            print(f"Error loading flow {path}: {e}")
            return None

    def get_flow(self, name: str) -> Optional[InterviewFlow]:
        """Get a flow by name."""
        return self.flows.get(name)

    def get_greeting(self, flow_name: str) -> str:
        """Get the greeting for a flow."""
        flow = self.get_flow(flow_name)
        return flow.greeting if flow else "Hello, thank you for taking our call."

    def get_question(self, flow_name: str, index: int) -> Optional[Question]:
        """Get a specific question from a flow."""
        flow = self.get_flow(flow_name)
        if flow and 0 <= index < len(flow.questions):
            return flow.questions[index]
        return None

    def get_closing(self, flow_name: str) -> str:
        """Get the closing message for a flow."""
        flow = self.get_flow(flow_name)
        return flow.closing if flow else "Thank you for your time. Goodbye."

    def get_total_questions(self, flow_name: str) -> int:
        """Get the total number of questions in a flow."""
        flow = self.get_flow(flow_name)
        return len(flow.questions) if flow else 0

    def is_complete(self, flow_name: str, question_index: int) -> bool:
        """Check if all questions have been asked."""
        return question_index >= self.get_total_questions(flow_name)


class ConversationState:
    """Tracks the state of an ongoing interview conversation."""

    def __init__(self, flow_name: str, engine: InterviewEngine):
        self.flow_name = flow_name
        self.engine = engine
        self.current_question_index = 0
        self.responses: dict[str, str] = {}
        self.extracted_data: dict[str, dict] = {}
        self.retry_count = 0
        self.phase = "greeting"  # greeting, questioning, closing, complete

    def advance(self):
        """Move to the next question."""
        self.current_question_index += 1
        self.retry_count = 0
        if self.engine.is_complete(self.flow_name, self.current_question_index):
            self.phase = "closing"

    def get_current_prompt(self) -> str:
        """Get the current prompt based on conversation phase."""
        if self.phase == "greeting":
            self.phase = "questioning"
            return self.engine.get_greeting(self.flow_name)
        elif self.phase == "questioning":
            question = self.engine.get_question(
                self.flow_name, self.current_question_index
            )
            return question.prompt if question else self.engine.get_closing(self.flow_name)
        elif self.phase == "closing":
            self.phase = "complete"
            return self.engine.get_closing(self.flow_name)
        return ""

    def record_response(self, response: str, extracted: Optional[dict] = None):
        """Record a candidate's response."""
        question = self.engine.get_question(
            self.flow_name, self.current_question_index
        )
        if question:
            self.responses[question.key] = response
            if extracted:
                self.extracted_data[question.key] = extracted

    def should_retry(self, max_retries: int = 2) -> bool:
        """Check if we should retry the current question."""
        return self.retry_count < max_retries

    def increment_retry(self):
        """Increment the retry counter."""
        self.retry_count += 1

    def is_complete(self) -> bool:
        """Check if the interview is complete."""
        return self.phase == "complete"
