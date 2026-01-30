# Voice Recruitment Agent

Real-time AI-powered voice recruitment screening using **Ultravox** + **Twilio** + **FastAPI**.

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│   Twilio    │◀───▶│   Ultravox   │◀───▶│  Candidate  │
│  (PSTN)     │     │  (Real-time  │     │   Phone     │
│             │     │   Voice AI)  │     │             │
└─────────────┘     └──────────────┘     └─────────────┘
                           ▲
                           │ WebSocket
                           │
                    ┌──────┴───────┐
                    │  FastAPI     │
                    │  (Orchestr.) │
                    └──────┬───────┘
                           │
                    ┌──────▼───────┐
                    │  PostgreSQL  │
                    └──────────────┘
```

**Flow:**
1. FastAPI creates Ultravox call → gets `joinUrl` (WebSocket)
2. Twilio calls candidate → streams audio to Ultravox via `joinUrl`
3. Ultravox handles real-time conversation (~150ms latency)
4. Results stored in PostgreSQL

## Quick Start

### 1. Prerequisites
- Python 3.11+
- Docker (for PostgreSQL)
- Ultravox account (30 min free)
- Twilio account with Voice

### 2. Setup

```bash
cd voice-recruitment-agent

# Start PostgreSQL
docker-compose up -d db

# Install dependencies
pip install -r requirements.txt

# Run the server
python -m app.main
```

### 3. Make a Test Call

```bash
# Create a candidate
curl -X POST http://localhost:8000/api/candidates \
  -H "Content-Type: application/json" \
  -d '{"phone": "+1234567890", "name": "John Doe"}'

# Initiate screening call
curl -X POST http://localhost:8000/api/calls/initiate \
  -H "Content-Type: application/json" \
  -d '{
    "candidate_id": 1,
    "job_title": "Software Engineer",
    "company_name": "Acme Inc"
  }'
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/candidates` | Create candidate |
| GET | `/api/candidates` | List candidates |
| GET | `/api/candidates/{id}` | Get candidate details |
| POST | `/api/calls/initiate` | Start screening call |
| GET | `/api/sessions` | List call sessions |
| POST | `/api/calls/{sid}/end` | End active call |
| GET | `/api/flows` | List interview flows |
| POST | `/api/test/ultravox` | Test Ultravox connection |

## Interview Flows

Flows are defined in `flows/screening.yaml`:

```yaml
name: "initial_screening"
greeting: "Hello..."

questions:
  - key: "experience"
    prompt: "Tell me about your work experience?"
    extract: ["years_experience", "skills"]

  - key: "availability"
    prompt: "When can you start?"

closing: "Thank you for your time..."
```

## Cost

- **Ultravox**: $0.05/min (30 min free)
- **Twilio**: ~$0.01/min for calls

Total: ~$0.06/min per screening call

## Environment Variables

```
ULTRAVOX_API_KEY=your_key
TWILIO_ACCOUNT_SID=your_sid
TWILIO_AUTH_TOKEN=your_token
TWILIO_PHONE_NUMBER=+1234567890
DATABASE_URL=postgresql+asyncpg://...
BASE_URL=https://your-domain.com
```

## For Production

1. Use ngrok or deploy to get a public URL
2. Set `BASE_URL` to your public URL
3. Configure Twilio webhook URL for incoming calls
