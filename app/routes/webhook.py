from datetime import datetime
from fastapi import APIRouter, Form, Query, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models.call_session import CallSession, CallStatus as CallStatusEnum

router = APIRouter(prefix="/webhook", tags=["webhook"])


@router.post("/status")
async def handle_status(
    session_id: int = Query(None),
    CallSid: str = Form(...),
    CallStatus: str = Form(...),
    CallDuration: int = Form(default=0),
    db: AsyncSession = Depends(get_db),
):
    """Handle call status callbacks from Twilio."""
    # Find session by ID or call SID
    if session_id:
        result = await db.execute(
            select(CallSession).where(CallSession.id == session_id)
        )
    else:
        result = await db.execute(
            select(CallSession).where(CallSession.twilio_call_sid == CallSid)
        )
    session = result.scalar_one_or_none()

    if session:
        # Map Twilio status to our status
        status_map = {
            "initiated": CallStatusEnum.INITIATED.value,
            "ringing": CallStatusEnum.RINGING.value,
            "in-progress": CallStatusEnum.IN_PROGRESS.value,
            "completed": CallStatusEnum.COMPLETED.value,
            "busy": CallStatusEnum.BUSY.value,
            "no-answer": CallStatusEnum.NO_ANSWER.value,
            "failed": CallStatusEnum.FAILED.value,
            "canceled": CallStatusEnum.FAILED.value,
        }

        new_status = status_map.get(CallStatus.lower())
        if new_status:
            session.status = new_status

        # Update timestamps on call end
        if CallStatus.lower() in ["completed", "busy", "no-answer", "failed", "canceled"]:
            session.ended_at = datetime.utcnow()
            session.duration_seconds = CallDuration

        await db.commit()

    return {"status": "received"}


@router.post("/incoming")
async def handle_incoming(
    From: str = Form(...),
    To: str = Form(...),
    CallSid: str = Form(...),
    db: AsyncSession = Depends(get_db),
):
    """
    Handle incoming calls - create Ultravox session and return TwiML.

    For incoming calls, you'd create an Ultravox call and return TwiML
    that streams to the joinUrl. This requires additional setup.
    """
    # For now, return a simple message
    # Full implementation would create Ultravox call and stream to it
    response = """<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Say>Thank you for calling. Our AI recruitment system is currently set up for outbound calls only. Please wait for our call. Goodbye.</Say>
    <Hangup/>
</Response>"""
    return Response(content=response, media_type="application/xml")
