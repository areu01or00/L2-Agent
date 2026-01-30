#!/usr/bin/env python3
"""Simple CLI to make recruitment calls."""

import httpx
import time
import sys
import os
from datetime import datetime
from pathlib import Path

BASE_URL = "http://localhost:8000"
DATA_DIR = Path(__file__).parent / "data"


def create_candidate(phone: str, name: str = "Candidate"):
    response = httpx.post(
        f"{BASE_URL}/api/candidates",
        json={"phone": phone, "name": name},
    )
    if response.status_code == 200:
        data = response.json()
        print(f"Created candidate #{data['id']}: {name} ({phone})")
        return data["id"]
    elif response.status_code == 400:
        candidates = httpx.get(f"{BASE_URL}/api/candidates").json()
        for c in candidates:
            if c["phone"] == phone:
                print(f"Found existing candidate #{c['id']}: {c['name']} ({phone})")
                return c["id"]
    print(f"Error: {response.text}")
    return None


def initiate_call(candidate_id: int, job_title: str = "Software Engineer", company: str = "Acme Inc"):
    response = httpx.post(
        f"{BASE_URL}/api/calls/initiate",
        json={
            "candidate_id": candidate_id,
            "job_title": job_title,
            "company_name": company,
        },
        timeout=30.0,
    )
    if response.status_code == 200:
        data = response.json()
        print(f"Call initiated! Session #{data['id']}")
        print(f"Your phone should ring now...\n")
        return data["id"]
    print(f"Error: {response.text}")
    return None


def get_transcript(session_id: int):
    response = httpx.get(f"{BASE_URL}/api/sessions/{session_id}/transcript", timeout=30.0)
    if response.status_code == 200:
        return response.json()
    return None


def save_transcript(phone: str, name: str, job: str, company: str, session_id: int, transcript_data: dict):
    """Save transcript to data folder."""
    DATA_DIR.mkdir(exist_ok=True)

    # Clean phone number for filename
    clean_phone = phone.replace("+", "").replace(" ", "")
    clean_name = name.replace(" ", "_").lower()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    filename = f"{clean_phone}_{clean_name}_{timestamp}.txt"
    filepath = DATA_DIR / filename

    with open(filepath, "w") as f:
        f.write(f"RECRUITMENT CALL TRANSCRIPT\n")
        f.write(f"{'=' * 50}\n\n")
        f.write(f"Candidate: {name}\n")
        f.write(f"Phone: {phone}\n")
        f.write(f"Position: {job}\n")
        f.write(f"Company: {company}\n")
        f.write(f"Session ID: {session_id}\n")
        f.write(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"\n{'=' * 50}\n")
        f.write(f"SUMMARY\n")
        f.write(f"{'=' * 50}\n\n")
        f.write(transcript_data.get("short_summary") or transcript_data.get("summary") or "No summary available")
        f.write(f"\n\n{'=' * 50}\n")
        f.write(f"TRANSCRIPT\n")
        f.write(f"{'=' * 50}\n\n")
        f.write(transcript_data.get("transcript") or "No transcript available")
        f.write("\n")

    print(f"\nTranscript saved to: {filepath}")
    return filepath


def wait_for_call_end(session_id: int):
    print("Waiting for call to complete... (Press Ctrl+C to check transcript early)\n")
    try:
        while True:
            response = httpx.get(f"{BASE_URL}/api/sessions/{session_id}")
            if response.status_code == 200:
                data = response.json()
                status = data.get("status")
                if status in ["completed", "failed", "no_answer", "busy"]:
                    print(f"Call ended: {status}")
                    return True
            time.sleep(3)
    except KeyboardInterrupt:
        print("\nChecking transcript...")
        return True


def list_transcripts():
    """List all saved transcripts."""
    DATA_DIR.mkdir(exist_ok=True)
    files = sorted(DATA_DIR.glob("*.txt"), reverse=True)
    if not files:
        print("No transcripts found.")
        return
    print("\nSaved transcripts:\n")
    for f in files:
        print(f"  {f.name}")
    print(f"\nTotal: {len(files)} transcripts in {DATA_DIR}/")


def main():
    print("\n=== Voice Recruitment Agent ===\n")

    if len(sys.argv) > 1:
        if sys.argv[1] == "transcript":
            session_id = input("Enter session ID: ").strip()
            if session_id:
                result = get_transcript(int(session_id))
                if result:
                    print(f"\n--- Summary ---\n{result.get('short_summary', 'N/A')}\n")
                    print(f"--- Transcript ---\n{result.get('transcript', 'No transcript yet')}")
                else:
                    print("Could not get transcript")
            return
        elif sys.argv[1] == "list":
            list_transcripts()
            return

    # Get phone number
    phone = input("Phone number (with country code, e.g. +918147813412): ").strip()
    if not phone:
        print("No phone number provided.")
        return
    if not phone.startswith("+"):
        phone = "+" + phone

    name = input("Candidate name [Candidate]: ").strip() or "Candidate"
    job = input("Job title [Software Engineer]: ").strip() or "Software Engineer"
    company = input("Company name [Acme Inc]: ").strip() or "Acme Inc"

    # Create candidate
    candidate_id = create_candidate(phone, name)
    if not candidate_id:
        return

    print(f"\nWill call {name} at {phone} for {job} role at {company}")
    confirm = input("Proceed? [y/N]: ").strip().lower()
    if confirm != "y":
        print("Cancelled.")
        return

    # Make call
    print("\nInitiating call...\n")
    session_id = initiate_call(candidate_id, job, company)
    if not session_id:
        return

    # Wait for call to end
    wait_for_call_end(session_id)

    # Get transcript
    print("\nFetching transcript...\n")
    time.sleep(2)
    result = get_transcript(session_id)

    if result:
        # Save to file
        save_transcript(phone, name, job, company, session_id, result)

        # Print to console
        print("\n" + "=" * 50)
        print("SUMMARY")
        print("=" * 50)
        print(result.get("short_summary") or result.get("summary") or "No summary available")
        print("\n" + "=" * 50)
        print("TRANSCRIPT")
        print("=" * 50)
        print(result.get("transcript") or "No transcript available")
    else:
        print("Could not retrieve transcript. Try: python call.py transcript")


if __name__ == "__main__":
    main()
