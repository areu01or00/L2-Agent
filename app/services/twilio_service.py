from typing import Optional
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse, Connect, Stream
from app.config import get_settings

settings = get_settings()


class TwilioService:
    """Service for handling Twilio Voice API interactions with Ultravox."""

    def __init__(self):
        self.client = Client(
            settings.twilio_account_sid,
            settings.twilio_auth_token,
        )
        self.phone_number = settings.twilio_phone_number
        self.base_url = settings.base_url

    def initiate_call_with_ultravox(
        self,
        to_number: str,
        join_url: str,
        session_id: int,
    ) -> Optional[str]:
        """
        Initiate an outbound call that connects to Ultravox via WebSocket.

        Args:
            to_number: Phone number to call
            join_url: Ultravox WebSocket URL from create_call
            session_id: Internal session ID for tracking

        Returns:
            Twilio Call SID or None if failed
        """
        # Generate TwiML that streams to Ultravox
        twiml = self.generate_stream_twiml(join_url)

        try:
            call = self.client.calls.create(
                to=to_number,
                from_=self.phone_number,
                twiml=twiml,
                status_callback=f"{self.base_url}/webhook/status?session_id={session_id}",
                status_callback_event=["initiated", "ringing", "answered", "completed"],
                status_callback_method="POST",
            )
            return call.sid
        except Exception as e:
            print(f"Error initiating call: {e}")
            return None

    def generate_stream_twiml(self, join_url: str) -> str:
        """
        Generate TwiML that connects Twilio to Ultravox WebSocket.

        Args:
            join_url: Ultravox WebSocket URL

        Returns:
            TwiML string
        """
        response = VoiceResponse()

        # Connect to Ultravox via bidirectional stream
        connect = Connect()
        stream = Stream(url=join_url)
        connect.append(stream)
        response.append(connect)

        return str(response)

    def generate_incoming_twiml(self, join_url: str) -> str:
        """Generate TwiML for incoming calls."""
        return self.generate_stream_twiml(join_url)

    def end_call(self, call_sid: str) -> bool:
        """End an active call."""
        try:
            self.client.calls(call_sid).update(status="completed")
            return True
        except Exception as e:
            print(f"Error ending call: {e}")
            return False

    def get_call_status(self, call_sid: str) -> Optional[str]:
        """Get the current status of a call."""
        try:
            call = self.client.calls(call_sid).fetch()
            return call.status
        except Exception as e:
            print(f"Error getting call status: {e}")
            return None


# Singleton instance
twilio_service = TwilioService()
