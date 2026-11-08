import json
import os
import requests

# We will use HuggingFace's open dataset API to pull actual YouTube transcripts 
# to bypass YouTube's IP blocks on Google Cloud.
DATASET_URL = "https://datasets-server.huggingface.co/rows?dataset=jan-hq%2Fyoutube_transcripts_raw&config=default&split=train&offset=0&length=15"
OUTPUT_FILE = "ml_pipeline/raw_transcripts.json"

def fetch_transcripts():
    print("Fetching raw, unstructured YouTube transcripts from HuggingFace...")
    try:
        response = requests.get(DATASET_URL)
        response.raise_for_status()
        rows = response.json().get("rows", [])
        
        dataset = []
        for row in rows:
            data = row["row"]
            dataset.append({
                "video_id": data["video_id"],
                "text": data["transcript_chunk"]
            })
            
        # Save to disk safely
        os.makedirs("ml_pipeline", exist_ok=True)
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            json.dump(dataset, f, indent=4)
            
        print(f"\nDone! Saved {len(dataset)} perfectly messy, raw YouTube transcripts to {OUTPUT_FILE}.")
        
    except Exception as e:
        print(f"Failed to fetch from HuggingFace: {e}")

if __name__ == "__main__":
    fetch_transcripts()
