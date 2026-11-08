import json
import os
import time
from youtube_transcript_api import YouTubeTranscriptApi

# High-quality academic engineering lectures (MIT OCW, Stanford, Harvard CS50, NPTEL)
VIDEO_IDS = [
    "HtSuA80QTyo",
    "Zc54gFhdpLA",
    "B7hVxCmfPtM",
    "jGwO_UgTS7I",
    "UzxYlbK2c7E",
    "jjqgP9dpD1k",
    "kCc8FmEb1nY",
    "L3LMbpZIKhQ",
    "8rXD5-xhemo",
    "rmVRLeJRkl4",
    "QDX-1M5Nj7s",
    "cKxRvEZd3Mw",
    "tIeHLnjs5U8",
    "h0e2HAPTGF4",
    "4b4MUYve_U8",
    "het9HFqo1TQ",
    "iZTeva0WSTQ",
    "nt63k3bfXS0",
    "lDwow4aOrtg",
    "8NYoQiRANpg",
    "rjbkWSTjHzM",
    "iVOxMcumR4A",
    "wr9gUr-eWdA",
    "MfIjxPh6Pys",
    "zUazLXZZA2U",
    "ORrStCArmP4",
    "rVfZHWTwXSA",
    "tw6cmL5STuY",
    "dyb_cFywuik",
    "YQA9lLdLig8",
    "d5gaWTo6kDM",
    "QFu5nuc-S0s",
    "0rt2CsEQv6U",
    "pLhPQynL0tY",
    "vVGXPRjtAJE",
    "UltwJqpNA04",
    "HCSPIH3I-vc",
    "dIb-DujRNEo",
    "5TBsXGdmkc0",
    "E0fQWFNqGgg",
    "FVuv5MPBzPI",
    "jc8gSY3yYq0",
    "io9oIBbmfIE",
    "MU1GBAoGvks",
    "jANz2E2OyiA",
    "PF4Y9L_OF3o",
    "8VQUNJajBH8",
    "5XD-Aqp3eRQ",
    "iyvMKgfdf2I",
    "O5xqHezaVoA",
    "Qs_j5wRbVr8",
    "xOS0BhhdUbo",
    "4MTtfTZnH5Y",
    "zDKTnYDbMkE",
    "Ih1LDnPijFU",
    "EhQzMMLpJ7s",
    "R4-P79KgSMg",
    "otVJhcf3NsU",
    "we3lpRR5G2k",
    "lLCck9FH6z4",
    "VSm5-CX4QaM",
    "F9LGHxDHUlU",
    "qNUbPw62-rk",
    "Kk4ukdWqKPM",
    "Cw2b7h6yHMo",
    "baP4QOTn9Xo",
    "Vxtr6gmP8oA",
    "8osqPNCzfVU",
    "xRVEUu7dOTI",
    "MdwrohqA-HE",
    "TOVOsR1C-nY",
    "BkJVlno6TWs",
    "yB6ZTcDxw9E",
    "gW8_YNXQtpQ",
    "rUVM4l_NjYc",
    "Jj4SxMlNAws",
    "LI1Du07f72Q",
    "UXVD7mH-W7I",
    "j_pEETjE1PA",
    "bVHSb1Snrh8",
    "YrTcbRsMPTw",
    "w6gNqS8hyZA",
    "zbyokA1vzOo",
    "tP1-U7XPXMw",
    "17A2iSk5ymw",
    "omKV0QBKmIA",
    "oTPWQaqv7_k",
    "kUoP46c8UA4",
    "SYZMXtzbcRo",
    "AbTPsUtdqVU",
    "xz7leMUiWHY",
    "w3coRFpyddQ",
    "kI8aOYA_G7k",
    "CG9iLLhqQF8",
    "VO6PeW6AePs",
    "_gGRBWaRpAQ",
    "hKgUlpcZ1eI",
    "g-Y5a4WDe7g",
    "ZwYtqTaZ2io",
    "1vB7VjB20cc",
    "FLjn0H2bCvA",
    "FWQ2SvE-nbM",
    "k3_qIfRogyY",
    "gFwr2KxZ1pc",
    "ENLEjGozrio",
    "3bPhDUSAUYI",
    "R-AG4-qZs1A",
    "3y2-IaBeIs0", 
    "lK9gx4q_vfI",
    "nknYY32RGXQ",
    "In7jB8TUGPA",
    "S3EId9uatxI",
    "h2kBNEShsiE",
    "_lR3RjvYvF4",
    "hKK59rfpXL0",
    "HHAilAC3cXw",
    "gdHWoQWZGkk",
    "2XUhKpH0p4M",
    "_3ahmI5vpKY", 
    "2d8iP2_cS-U",
    "Yt1Sw6yWjlw",
    "vUPAOU2NPls",
    "nZromH6F7R0",
    "ATK6fm3cYfI",
    "Do8cVbx-HOs",
    "vyohzuTkty8",
    "ibi5hvw6f3g", 
    "0r2NJdalzDw",
    "ZrgVlfNduj8",
    "Br-Ozg9D4mc",
    "Cq_pbQYO3M8",
    "ZeoqOybAzdc",
    "jGwO_UgTS7I",
    "4b4MUYve_U8",
    "het9HFqo1TQ",
    "iZTeva0WSTQ",
    "nt63k3bfXS0",
    "lDwow4aOrtg",
    "8NYoQiRANpg",
    "rjbkWSTjHzM",
    "iVOxMcumR4A",
    "wr9gUr-eWdA",
    "MfIjxPh6Pys",
    "zUazLXZZA2U",
    "ORrStCArmP4",
    "rVfZHWTwXSA",
    "tw6cmL5STuY",
    "dyb_cFywuik",
    "YQA9lLdLig8",
    "d5gaWTo6kDM",
    "QFu5nuc-S0s",
    "0rt2CsEQv6U",
    "pLhPQynL0tY",
]

OUTPUT_FILE = "ml_pipeline/raw_transcripts.json"

def fetch_transcripts():
    # Load existing data first to prevent duplicate fetches
    existing_data = []
    existing_ids = set()
    if os.path.exists(OUTPUT_FILE):
        try:
            with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
                existing_data = json.load(f)
            existing_ids = {item["video_id"] for item in existing_data}
            print(f"Loaded {len(existing_data)} existing transcripts from disk.")
        except Exception as e:
            print(f"Could not load existing file: {e}")

    print(f"Checking {len(VIDEO_IDS)} videos...")
    dataset = existing_data.copy()

    fetched_count = 0
    for vid in VIDEO_IDS:
        if vid in existing_ids:
            print(f"  -> Skipping {vid} (Already in dataset)")
            continue

        print(f"  -> Fetching {vid}...")
        try:
            # Fetch the transcript (default English)
            ytt_api = YouTubeTranscriptApi()
            transcript_list = ytt_api.list(vid)
            transcript = transcript_list.find_transcript(['en', 'en-US', 'en-GB'])
            
            # Combine all the text segments into one big string
            transcript_data = transcript.fetch()
            full_text = " ".join([t.text for t in transcript_data])
            
            # Clean up newlines and extra spaces
            full_text = full_text.replace('\n', ' ').replace('  ', ' ')
            
            dataset.append({
                "video_id": vid,
                "text": full_text
            })
            existing_ids.add(vid)
            fetched_count += 1
            print(f"     Success. Fetched {len(full_text.split())} words.")
            
            # Wait 5 seconds between requests to avoid YouTube's anti-bot IP ban (Error 429)
            time.sleep(5)
            
        except Exception as e:
            print(f"     Failed: {e}")

    # Save to disk safely
    os.makedirs("ml_pipeline", exist_ok=True)
    if dataset:
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            json.dump(dataset, f, indent=4)
        print(f"\nDone! Saved {len(dataset)} raw transcripts to {OUTPUT_FILE}.")
    else:
        print("\nNo transcripts were fetched (YouTube may have blocked the IP temporarily).")

if __name__ == "__main__":
    fetch_transcripts()
