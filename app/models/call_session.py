from datetime import datetime
from enum import Enum
from typing import Optional, TYPE_CHECKING
from sqlalchemy import ForeignKey, String, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.candidate import Candidate


class CallStatus(str, Enum):
    INITIATED = "initiated"
    RINGING = "ringing"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    NO_ANSWER = "no_answer"
    BUSY = "busy"


class CallSession(Base):
    __tablename__ = "call_sessions"

    candidate_id: Mapped[int] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    twilio_call_sid: Mapped[Optional[str]] = mapped_column(
        String(50), unique=True, nullable=True
    )
    ultravox_call_id: Mapped[Optional[str]] = mapped_column(
        String(100), nullable=True
    )
    flow_name: Mapped[str] = mapped_column(String(100), default="screening")
    status: Mapped[str] = mapped_column(
        String(50), default=CallStatus.INITIATED.value
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    ended_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    duration_seconds: Mapped[Optional[int]] = mapped_column(nullable=True)
    transcript: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    current_question_index: Mapped[int] = mapped_column(default=0)
    conversation_context: Mapped[Optional[dict]] = mapped_column(
        JSON, nullable=True, default=dict
    )

    # Relationships
    candidate: Mapped["Candidate"] = relationship(
        "Candidate", back_populates="call_sessions"
    )
    responses: Mapped[list["ProfileResponse"]] = relationship(
        "ProfileResponse", back_populates="session", lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<CallSession(id={self.id}, status={self.status})>"


class ProfileResponse(Base):
    __tablename__ = "profile_responses"

    session_id: Mapped[int] = mapped_column(
        ForeignKey("call_sessions.id", ondelete="CASCADE"), index=True
    )
    question_key: Mapped[str] = mapped_column(String(100))
    raw_response: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    extracted_data: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    confidence_score: Mapped[Optional[float]] = mapped_column(nullable=True)

    # Relationships
    session: Mapped["CallSession"] = relationship(
        "CallSession", back_populates="responses"
    )

    def __repr__(self) -> str:
        return f"<ProfileResponse(id={self.id}, question_key={self.question_key})>"
