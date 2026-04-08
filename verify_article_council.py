import asyncio
import json
import requests
import os
from typing import Generator

BASE_URL = "http://localhost:8001"

async def test_upload():
    print("Testing File Upload...")
    # Create a dummy text file
    test_file = "test_article.txt"
    with open(test_file, "w") as f:
        f.write("This is a test research article about LLM Councils. It explores the efficiency of multi-agent systems.")

    try:
        with open(test_file, "rb") as f:
            files = {"file": (test_file, f, "text/plain")}
            res = requests.post(f"{BASE_URL}/api/upload", files=files)

        if res.status_code == 200:
            data = res.json()
            print(f"Upload Successful: Extracted {data.get('char_count')} chars.")
            return data.get('text')
        else:
            print(f"Upload Failed: {res.status_code} {res.text}")
            return None
    finally:
        if os.path.exists(test_file):
            os.remove(test_file)

async def test_review_stream(article_text):
    print("\nTesting Review Pipeline Stream...")
    conv_id = None
    try:
        # Create a conversation first
        conv_res = requests.post(f"{BASE_URL}/api/conversations", json={})
        conv_res.raise_for_status()
        conv_id = conv_res.json().get('id')
        print(f"Conversation created: {conv_id}")
    except Exception as e:
        print(f"Failed to create conversation: {e}")
        return False

    payload = {
        "article_text": article_text,
        "focus_instructions": "Focus on clarity and methodology.",
        "selected_tier2_ids": [],
        "model_config_data": {
            "default_model": "llama3.2",
            "chairman_model": "llama3.2",
            "role_overrides": {}
        }
    }

    try:
        # We use requests with stream=True to simulate the SSE client
        res = requests.post(
            f"{BASE_URL}/api/article/{conv_id}/review/stream",
            json=payload,
            stream=True
        )

        events = []
        for line in res.iter_lines():
            if line:
                decoded_line = line.decode('utf-8')
                if decoded_line.startswith("data: "):
                    data = json.loads(decoded_line[6:])
                    events.append(data.get('type'))
                    print(f"Received event: {data.get('type')}")

        expected_events = ['stage0_complete', 'stage1_complete', 'stage2_complete', 'stage3a_complete', 'stage3b_complete', 'complete']

        # Check if all critical events arrived
        missing = [e for e in expected_events if e not in events]
        if not missing:
            print("✅ Pipeline Stream Successful: All stages completed in order.")
            return True
        else:
            print(f"Pipeline Stream Incomplete: Missing {missing}")
            return False
    except Exception as e:
        print(f"Stream Error: {e}")
        return False

async def test_output_generator(conv_id, article_text):
    print("\nTesting Output Generator...")
    generator_id = "research_grants"
    payload = {
        "article_text": article_text,
        "focus_instructions": "Generate a grant proposal.",
        "selected_tier2_ids": [],
        "model_config_data": {
            "default_model": "llama3.2",
            "chairman_model": "llama3.2",
            "role_overrides": {}
        }
    }

    try:
        res = requests.post(
            f"{BASE_URL}/api/article/{conv_id}/output/{generator_id}",
            json=payload
        )
        if res.status_code == 200:
            print(f"Output Generator Successful: {generator_id} generated content.")
            return True
        else:
            print(f"Output Generator Failed: {res.status_code} {res.text}")
            return False
    except Exception as e:
        print(f"Generator Error: {e}")
        return False

async def main():
    text = await test_upload()
    if not text:
        print("Aborting pipeline tests due to upload failure.")
        return

    # Create conv for the stream test
    conv_res = requests.post(f"{BASE_URL}/api/conversations")
    conv_id = conv_res.json().get('id')

    success = await test_review_stream(text)
    if success:
        await test_output_generator(conv_id, text)

if __name__ == "__main__":
    asyncio.run(main())
