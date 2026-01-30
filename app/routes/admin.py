from typing import Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models.candidate import Candidate, CandidateStatus
from app.models.call_session import CallSession, CallStatus, ProfileResponse
from app.services.twilio_service import twilio_service
from app.services.ultravox_service import ultravox_service
from app.services.planner_service import planner_service
from app.services.interview_engine import InterviewEngine

router = APIRouter(prefix="/api", tags=["admin"])

# Interview engine for loading flows
interview_engine = InterviewEngine()


# Request/Response Models
class CandidateCreate(BaseModel):
    phone: str
    name: Optional[str] = None
    email: Optional[str] = None


class CandidateResponse(BaseModel):
    id: int
    phone: str
    name: Optional[str]
    email: Optional[str]
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class InitiateCallRequest(BaseModel):
    candidate_id: int
    flow_name: str = "initial_screening"
    job_title: str = "the position"
    company_name: str = "our company"


class InitiateWithDirectiveRequest(BaseModel):
    candidate_id: int
    directive: str
    voice: str = "Chinmay-English-Indian"


class GenerateDirectiveRequest(BaseModel):
    brief_path: str
    model: str = "moonshotai/kimi-k2-0905"


class CallSessionResponse(BaseModel):
    id: int
    candidate_id: int
    twilio_call_sid: Optional[str]
    ultravox_call_id: Optional[str]
    flow_name: str
    status: str
    started_at: Optional[datetime]
    ended_at: Optional[datetime]
    duration_seconds: Optional[int]
    created_at: datetime

    class Config:
        from_attributes = True


class ProfileResponseItem(BaseModel):
    id: int
    question_key: str
    raw_response: Optional[str]
    extracted_data: Optional[dict]
    confidence_score: Optional[float]

    class Config:
        from_attributes = True


class CandidateDetailResponse(BaseModel):
    candidate: CandidateResponse
    sessions: list[CallSessionResponse]
    responses: list[ProfileResponseItem]


# Candidate Endpoints
@router.post("/candidates", response_model=CandidateResponse)
async def create_candidate(
    data: CandidateCreate,
    db: AsyncSession = Depends(get_db),
):
    """Create a new candidate."""
    # Check if candidate already exists
    result = await db.execute(
        select(Candidate).where(Candidate.phone == data.phone)
    )
    existing = result.scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=400, detail="Candidate with this phone already exists")

    candidate = Candidate(
        phone=data.phone,
        name=data.name,
        email=data.email,
        status=CandidateStatus.NEW.value,
    )
    db.add(candidate)
    await db.commit()
    await db.refresh(candidate)
    return candidate


@router.get("/candidates", response_model=list[CandidateResponse])
async def list_candidates(
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
):
    """List all candidates."""
    query = select(Candidate).offset(skip).limit(limit)
    if status:
        query = query.where(Candidate.status == status)
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/candidates/{candidate_id}", response_model=CandidateDetailResponse)
async def get_candidate(
    candidate_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get detailed candidate information including call history."""
    result = await db.execute(
        select(Candidate).where(Candidate.id == candidate_id)
    )
    candidate = result.scalar_one_or_none()
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    # Get all sessions for this candidate
    sessions_result = await db.execute(
        select(CallSession).where(CallSession.candidate_id == candidate_id)
    )
    sessions = sessions_result.scalars().all()

    # Get all responses
    responses = []
    for session in sessions:
        responses_result = await db.execute(
            select(ProfileResponse).where(ProfileResponse.session_id == session.id)
        )
        responses.extend(responses_result.scalars().all())

    return CandidateDetailResponse(
        candidate=candidate,
        sessions=sessions,
        responses=responses,
    )


# Call Endpoints
@router.post("/calls/initiate", response_model=CallSessionResponse)
async def initiate_call(
    data: InitiateCallRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Initiate an outbound screening call to a candidate.

    This will:
    1. Create an Ultravox call with the recruitment prompt
    2. Get the joinUrl for WebSocket streaming
    3. Use Twilio to call the candidate and connect to Ultravox
    """
    # Get candidate
    result = await db.execute(
        select(Candidate).where(Candidate.id == data.candidate_id)
    )
    candidate = result.scalar_one_or_none()
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    # Load flow and build questions
    flow = interview_engine.get_flow(data.flow_name)
    questions = None
    if flow:
        questions = [{"key": q.key, "prompt": q.prompt} for q in flow.questions]

    # Build the recruitment prompt
    candidate_name = candidate.name or "the candidate"
    system_prompt = ultravox_service.build_recruitment_prompt(
        candidate_name=candidate_name,
        job_title=data.job_title,
        company_name=data.company_name,
        questions=questions,
    )

    # Create Ultravox call
    ultravox_response = await ultravox_service.create_call(
        system_prompt=system_prompt,
        voice="Mark",
        first_speaker="FIRST_SPEAKER_AGENT",
    )

    if not ultravox_response:
        raise HTTPException(status_code=500, detail="Failed to create Ultravox call")

    join_url = ultravox_response.get("joinUrl")
    ultravox_call_id = ultravox_response.get("callId")

    if not join_url:
        raise HTTPException(status_code=500, detail="No joinUrl returned from Ultravox")

    # Create call session in database
    session = CallSession(
        candidate_id=candidate.id,
        flow_name=data.flow_name,
        status=CallStatus.INITIATED.value,
        ultravox_call_id=ultravox_call_id,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    # Initiate Twilio call with Ultravox joinUrl
    call_sid = twilio_service.initiate_call_with_ultravox(
        to_number=candidate.phone,
        join_url=join_url,
        session_id=session.id,
    )

    if not call_sid:
        session.status = CallStatus.FAILED.value
        await db.commit()
        raise HTTPException(status_code=500, detail="Failed to initiate Twilio call")

    # Update session with Twilio call SID
    session.twilio_call_sid = call_sid
    session.started_at = datetime.utcnow()
    candidate.status = CandidateStatus.CONTACTED.value
    await db.commit()
    await db.refresh(session)

    return session


@router.get("/sessions", response_model=list[CallSessionResponse])
async def list_sessions(
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
):
    """List all call sessions."""
    query = select(CallSession).offset(skip).limit(limit).order_by(
        CallSession.created_at.desc()
    )
    if status:
        query = query.where(CallSession.status == status)
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/sessions/{session_id}", response_model=CallSessionResponse)
async def get_session(
    session_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get details of a specific call session."""
    result = await db.execute(
        select(CallSession).where(CallSession.id == session_id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@router.post("/calls/{call_sid}/end")
async def end_call(
    call_sid: str,
    db: AsyncSession = Depends(get_db),
):
    """End an active call."""
    # End Twilio call
    twilio_success = twilio_service.end_call(call_sid)

    # Find and update session
    result = await db.execute(
        select(CallSession).where(CallSession.twilio_call_sid == call_sid)
    )
    session = result.scalar_one_or_none()

    if session and session.ultravox_call_id:
        # End Ultravox call
        await ultravox_service.end_call(session.ultravox_call_id)
        session.status = CallStatus.COMPLETED.value
        session.ended_at = datetime.utcnow()
        await db.commit()

    if not twilio_success:
        raise HTTPException(status_code=500, detail="Failed to end call")

    return {"status": "call ended"}


# Flow Endpoints
@router.get("/flows")
async def list_flows():
    """List available interview flows."""
    flows = []
    for name, flow in interview_engine.flows.items():
        flows.append({
            "name": name,
            "question_count": len(flow.questions),
            "questions": [{"key": q.key, "prompt": q.prompt} for q in flow.questions],
        })
    return flows


# Planner endpoints
@router.post("/planner/generate")
async def generate_directive(data: GenerateDirectiveRequest):
    """Generate a directive from a brief file using the planner."""
    directive = await planner_service.generate_directive_from_file(
        data.brief_path,
        data.model,
    )
    if not directive:
        raise HTTPException(status_code=500, detail="Failed to generate directive")
    return {"directive": directive}


@router.post("/calls/initiate-with-directive", response_model=CallSessionResponse)
async def initiate_call_with_directive(
    data: InitiateWithDirectiveRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Initiate a call with a custom directive (from planner).
    """
    # Get candidate
    result = await db.execute(
        select(Candidate).where(Candidate.id == data.candidate_id)
    )
    candidate = result.scalar_one_or_none()
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    # Append voice behavior rules directly to directive
    voice_rules = """

---
VOICE BEHAVIOR (IMPORTANT):
- Keep acknowledgments minimal - no "Oh", "Ah", "Wow", "Right right", "Okay okay"
- Don't double words ("great great", "no no")
- Don't over-react to answers - just note and move on
- Keep responses concise
"""
    full_directive = data.directive + voice_rules

    # Create Ultravox call with custom directive
    ultravox_response = await ultravox_service.create_call(
        system_prompt=full_directive,
        voice=data.voice,
        first_speaker="FIRST_SPEAKER_AGENT",
    )

    if not ultravox_response:
        raise HTTPException(status_code=500, detail="Failed to create Ultravox call")

    join_url = ultravox_response.get("joinUrl")
    ultravox_call_id = ultravox_response.get("callId")

    if not join_url:
        raise HTTPException(status_code=500, detail="No joinUrl returned from Ultravox")

    # Create call session
    session = CallSession(
        candidate_id=candidate.id,
        flow_name="custom_directive",
        status=CallStatus.INITIATED.value,
        ultravox_call_id=ultravox_call_id,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    # Initiate Twilio call
    call_sid = twilio_service.initiate_call_with_ultravox(
        to_number=candidate.phone,
        join_url=join_url,
        session_id=session.id,
    )

    if not call_sid:
        session.status = CallStatus.FAILED.value
        await db.commit()
        raise HTTPException(status_code=500, detail="Failed to initiate Twilio call")

    session.twilio_call_sid = call_sid
    session.started_at = datetime.utcnow()
    candidate.status = CandidateStatus.CONTACTED.value
    await db.commit()
    await db.refresh(session)

    return session


# Transcript endpoint
@router.get("/sessions/{session_id}/transcript")
async def get_transcript(
    session_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get transcript from a call session."""
    result = await db.execute(
        select(CallSession).where(CallSession.id == session_id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    if not session.ultravox_call_id:
        raise HTTPException(status_code=400, detail="No Ultravox call ID for this session")

    # Get transcript from Ultravox
    transcript = await ultravox_service.get_transcript(session.ultravox_call_id)
    summary = await ultravox_service.get_call_summary(session.ultravox_call_id)

    # Save to database
    session.transcript = transcript
    await db.commit()

    return {
        "session_id": session_id,
        "transcript": transcript,
        "summary": summary.get("summary"),
        "short_summary": summary.get("short_summary"),
    }


# Utility endpoints
@router.get("/voices")
async def list_voices():
    """List available Ultravox voices."""
    voices = await ultravox_service.list_voices()
    return {"voices": voices}


@router.post("/test/ultravox")
async def test_ultravox():
    """Test Ultravox API connection."""
    try:
        calls = await ultravox_service.list_calls()
        return {
            "status": "connected",
            "active_calls": len(calls),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ultravox connection failed: {str(e)}")
