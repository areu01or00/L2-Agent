from datetime import datetime
from typing import Optional


class TranscriptEntry:
    def __init__(
        self,
        speaker: str,
        text: str,
        timestamp: Optional[datetime] = None,
    ):
        self.speaker = speaker
        self.text = text
        self.timestamp = timestamp or datetime.utcnow()

    def to_dict(self) -> dict:
        return {
            "speaker": self.speaker,
            "text": self.text,
            "timestamp": self.timestamp.isoformat(),
        }


class TranscriptManager:
    def __init__(self):
        self.entries: list[TranscriptEntry] = []

    def add_entry(
        self,
        speaker: str,
        text: str,
        timestamp: Optional[datetime] = None,
    ):
        entry = TranscriptEntry(speaker, text, timestamp)
        self.entries.append(entry)

    def add_agent(self, text: str, timestamp: Optional[datetime] = None):
        self.add_entry("agent", text, timestamp)

    def add_candidate(self, text: str, timestamp: Optional[datetime] = None):
        self.add_entry("candidate", text, timestamp)

    def get_full_transcript(self) -> str:
        lines = []
        for entry in self.entries:
            timestamp = entry.timestamp.strftime("%H:%M:%S")
            speaker = entry.speaker.capitalize()
            lines.append(f"[{timestamp}] {speaker}: {entry.text}")
        return "\n".join(lines)

    def get_conversation_context(self, max_entries: int = 10) -> str:
        """Get recent conversation for LLM context."""
        recent = self.entries[-max_entries:] if len(self.entries) > max_entries else self.entries
        lines = []
        for entry in recent:
            role = "Assistant" if entry.speaker == "agent" else "User"
            lines.append(f"{role}: {entry.text}")
        return "\n".join(lines)

    def to_list(self) -> list[dict]:
        return [entry.to_dict() for entry in self.entries]

    def clear(self):
        self.entries = []
