from enum import Enum
from typing import Optional, TYPE_CHECKING
from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.call_session import CallSession


class CandidateStatus(str, Enum):
    NEW = "new"
    CONTACTED = "contacted"
    SCREENED = "screened"
    QUALIFIED = "qualified"
    DISQUALIFIED = "disqualified"


class Candidate(Base):
    __tablename__ = "candidates"

    phone: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(
        String(50), default=CandidateStatus.NEW.value
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    call_sessions: Mapped[list["CallSession"]] = relationship(
        "CallSession", back_populates="candidate", lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<Candidate(id={self.id}, phone={self.phone}, status={self.status})>"
