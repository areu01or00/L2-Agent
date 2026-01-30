#!/usr/bin/env python3
"""IDD Voice Agent - CLI Interface"""

import httpx
import time
import sys
import yaml
from datetime import datetime
from pathlib import Path

BASE_URL = "http://localhost:8000"
DATA_DIR = Path(__file__).parent / "data"
BRIEFS_DIR = Path(__file__).parent / "briefs"


def create_candidate(phone: str, name: str = "Candidate"):
    response = httpx.post(
        f"{BASE_URL}/api/candidates",
        json={"phone": phone, "name": name},
    )
    if response.status_code == 200:
        return response.json()["id"]
    elif response.status_code == 400:
        candidates = httpx.get(f"{BASE_URL}/api/candidates").json()
        for c in candidates:
            if c["phone"] == phone:
                return c["id"]
    print(f"Error: {response.text}")
    return None


def generate_directive(brief_path: str):
    """Call planner to generate directive from brief."""
    print("Generating directive from brief...")
    response = httpx.post(
        f"{BASE_URL}/api/planner/generate",
        json={"brief_path": brief_path},
        timeout=120.0,
    )
    if response.status_code == 200:
        data = response.json()
        print("Directive generated successfully.\n")
        return data.get("directive")
    print(f"Error generating directive: {response.text}")
    return None


def initiate_call_with_directive(candidate_id: int, directive: str, voice: str = "Chinmay-English-Indian"):
    """Start call with custom directive."""
    response = httpx.post(
        f"{BASE_URL}/api/calls/initiate-with-directive",
        json={
            "candidate_id": candidate_id,
            "directive": directive,
            "voice": voice,
        },
        timeout=30.0,
    )
    if response.status_code == 200:
        data = response.json()
        print(f"Call initiated! Session #{data['id']}")
        return data["id"]
    print(f"Error: {response.text}")
    return None


def get_transcript(session_id: int):
    response = httpx.get(f"{BASE_URL}/api/sessions/{session_id}/transcript", timeout=30.0)
    if response.status_code == 200:
        return response.json()
    return None


def save_transcript(brief: dict, session_id: int, transcript_data: dict):
    """Save transcript to data folder."""
    DATA_DIR.mkdir(exist_ok=True)

    target = brief.get("target", {})
    phone = target.get("phone", "unknown").replace("+", "").replace(" ", "")
    name = target.get("name", "unknown").replace(" ", "_").lower()
    company = target.get("company", "unknown").replace(" ", "_").lower()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    filename = f"{phone}_{name}_{company}_{timestamp}.txt"
    filepath = DATA_DIR / filename

    with open(filepath, "w") as f:
        f.write(f"IDD CALL TRANSCRIPT\n")
        f.write(f"{'=' * 60}\n\n")
        f.write(f"Target: {target.get('name')}\n")
        f.write(f"Phone: {target.get('phone')}\n")
        f.write(f"Role: {target.get('current_role')}\n")
        f.write(f"Company: {target.get('company')}\n")
        f.write(f"Session ID: {session_id}\n")
        f.write(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"\n{'=' * 60}\n")
        f.write(f"OBJECTIVES\n")
        f.write(f"{'=' * 60}\n\n")
        for obj in brief.get("objectives", []):
            f.write(f"- {obj}\n")
        f.write(f"\n{'=' * 60}\n")
        f.write(f"SUMMARY\n")
        f.write(f"{'=' * 60}\n\n")
        f.write(transcript_data.get("short_summary") or transcript_data.get("summary") or "No summary")
        f.write(f"\n\n{'=' * 60}\n")
        f.write(f"TRANSCRIPT\n")
        f.write(f"{'=' * 60}\n\n")
        f.write(transcript_data.get("transcript") or "No transcript")
        f.write("\n")

    print(f"\nTranscript saved: {filepath}")
    return filepath


def wait_for_call_end(session_id: int):
    print("Call in progress... (Ctrl+C to check transcript early)\n")
    try:
        while True:
            response = httpx.get(f"{BASE_URL}/api/sessions/{session_id}")
            if response.status_code == 200:
                status = response.json().get("status")
                if status in ["completed", "failed", "no_answer", "busy"]:
                    print(f"Call ended: {status}")
                    return True
            time.sleep(3)
    except KeyboardInterrupt:
        print("\nChecking transcript...")
        return True


def list_briefs():
    """List available briefs."""
    BRIEFS_DIR.mkdir(exist_ok=True)
    briefs = list(BRIEFS_DIR.glob("*.yaml")) + list(BRIEFS_DIR.glob("*.yml"))
    if not briefs:
        print("No briefs found in briefs/ folder.")
        print("Create a brief using briefs/example.yaml as template.")
        return
    print("\nAvailable briefs:\n")
    for i, b in enumerate(briefs, 1):
        with open(b) as f:
            data = yaml.safe_load(f)
        target = data.get("target", {})
        print(f"  {i}. {b.name}")
        print(f"     Target: {target.get('name')} @ {target.get('company')}")
        print()


def run_from_brief(brief_path: str):
    """Run a call from a brief file."""
    # Load brief
    with open(brief_path) as f:
        brief = yaml.safe_load(f)

    target = brief.get("target", {})
    print(f"\n{'=' * 60}")
    print(f"TARGET: {target.get('name')}")
    print(f"ROLE: {target.get('current_role')} @ {target.get('company')}")
    print(f"PHONE: {target.get('phone')}")
    print(f"{'=' * 60}")
    print(f"\nOBJECTIVES:")
    for obj in brief.get("objectives", []):
        print(f"  - {obj}")
    print()

    # Generate directive
    directive = generate_directive(brief_path)
    if not directive:
        return

    # Show directive preview
    print("=" * 60)
    print("GENERATED DIRECTIVE (preview)")
    print("=" * 60)
    print(directive[:1000] + "..." if len(directive) > 1000 else directive)
    print()

    confirm = input("Proceed with call? [y/N]: ").strip().lower()
    if confirm != "y":
        print("Cancelled.")
        return

    # Create/get candidate
    candidate_id = create_candidate(target.get("phone"), target.get("name"))
    if not candidate_id:
        return

    # Initiate call
    print("\nInitiating call...\n")
    session_id = initiate_call_with_directive(candidate_id, directive)
    if not session_id:
        return

    # Wait for completion
    wait_for_call_end(session_id)

    # Get transcript
    print("\nFetching transcript...\n")
    time.sleep(2)
    result = get_transcript(session_id)

    if result:
        save_transcript(brief, session_id, result)
        print("\n" + "=" * 60)
        print("SUMMARY")
        print("=" * 60)
        print(result.get("short_summary") or result.get("summary") or "No summary")
        print("\n" + "=" * 60)
        print("TRANSCRIPT")
        print("=" * 60)
        print(result.get("transcript") or "No transcript")


def main():
    print("\n" + "=" * 60)
    print("  IDD VOICE AGENT")
    print("=" * 60)

    if len(sys.argv) > 1:
        cmd = sys.argv[1]

        if cmd == "list":
            list_briefs()
            return

        if cmd == "run" and len(sys.argv) > 2:
            brief_path = sys.argv[2]
            if not Path(brief_path).exists():
                # Try briefs folder
                brief_path = BRIEFS_DIR / sys.argv[2]
            run_from_brief(str(brief_path))
            return

        if cmd == "transcript" and len(sys.argv) > 2:
            result = get_transcript(int(sys.argv[2]))
            if result:
                print(f"\n{result.get('transcript', 'No transcript')}")
            return

        if cmd == "help":
            print("""
Usage:
  python call.py                    Interactive mode
  python call.py list               List available briefs
  python call.py run <brief.yaml>   Run call from brief
  python call.py transcript <id>    Get transcript for session
            """)
            return

    # Interactive mode
    print("\nOptions:")
    print("  1. Run from brief file")
    print("  2. Quick call (no brief)")
    print()

    choice = input("Select [1/2]: ").strip()

    if choice == "1":
        list_briefs()
        brief_name = input("\nEnter brief filename: ").strip()
        if brief_name:
            brief_path = BRIEFS_DIR / brief_name
            if brief_path.exists():
                run_from_brief(str(brief_path))
            else:
                print(f"Brief not found: {brief_path}")

    elif choice == "2":
        # Quick call mode (original flow)
        phone = input("Phone number: ").strip()
        if not phone.startswith("+"):
            phone = "+" + phone
        name = input("Name [Target]: ").strip() or "Target"

        candidate_id = create_candidate(phone, name)
        if not candidate_id:
            return

        # Use default recruitment prompt
        response = httpx.post(
            f"{BASE_URL}/api/calls/initiate",
            json={"candidate_id": candidate_id},
            timeout=30.0,
        )
        if response.status_code == 200:
            session_id = response.json()["id"]
            print(f"Call initiated! Session #{session_id}")
            wait_for_call_end(session_id)
            time.sleep(2)
            result = get_transcript(session_id)
            if result:
                print(f"\nTranscript:\n{result.get('transcript')}")


if __name__ == "__main__":
    main()
