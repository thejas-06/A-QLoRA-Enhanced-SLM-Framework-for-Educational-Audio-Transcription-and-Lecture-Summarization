import json
import os
import time
import wikipedia

# High-quality academic engineering topics to simulate lecture transcripts
TOPICS = [
    "Machine learning",
    "Data structure",
    "Relational database",
    "Operating system",
    "Artificial neural network",
    "Computer network",
    "Algorithm",
    "Software engineering",
    "Cloud computing",
    "Cryptography"
]

OUTPUT_FILE = "ml_pipeline/raw_transcripts.json"

def fetch_texts():
    print(f"Fetching academic texts for {len(TOPICS)} topics...")
    dataset = []

    for topic in TOPICS:
        print(f"  -> Fetching: {topic}...")
        try:
            # Fetch the wikipedia article
            page = wikipedia.page(topic, auto_suggest=False)
            full_text = page.content
            
            # Clean up newlines and extra spaces
            full_text = full_text.replace('\n', ' ').replace('  ', ' ')
            
            dataset.append({
                "video_id": topic.replace(" ", "_"), # Using topic as ID
                "text": full_text
            })
            print(f"     Success. Fetched {len(full_text.split())} words.")
            time.sleep(2) # Prevent Wikipedia rate limit
        except Exception as e:
            print(f"     Failed: {e}")

    # Save to disk
    os.makedirs("ml_pipeline", exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(dataset, f, indent=4)
    
    print(f"\nDone! Saved {len(dataset)} raw academic texts to {OUTPUT_FILE}.")

if __name__ == "__main__":
    fetch_transcripts = fetch_texts()
