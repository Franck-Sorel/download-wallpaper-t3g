import os
import json
import asyncio
from telethon import TelegramClient
from telethon.errors import FloodWaitError
from dotenv import load_dotenv

# --- Load environment variables ---
load_dotenv()

api_id = int(os.getenv("API_ID"))
api_hash = os.getenv("API_HASH")
destination_chat = os.getenv("DESTINATION_CHAT")
download_path = os.getenv("DOWNLOAD_PATH", "./downloads")

# --- Paths ---
photo_dir = os.path.join(download_path, "photos")
video_dir = os.path.join(download_path, "videos")
db_file = os.path.join(download_path, "uploaded.json")

# --- Client ---
client = TelegramClient("session", api_id, api_hash)

def load_uploaded():
    if os.path.exists(db_file):
        with open(db_file, "r") as f:
            return set(json.load(f))
    return set()

def save_uploaded(uploaded_set):
    with open(db_file, "w") as f:
        json.dump(list(uploaded_set), f, indent=2)

async def upload_files_from(folder, uploaded, caption_prefix=""):
    count = 0
    for filename in sorted(os.listdir(folder)):
        filepath = os.path.join(folder, filename)
        if not os.path.isfile(filepath):
            continue
        if filepath in uploaded:
            continue

        try:
            print(f"📤 Uploading: {filepath}")
            await client.send_file(destination_chat, filepath, caption=f"{caption_prefix}{filename}")
            uploaded.add(filepath)
            count += 1

            # Save progress every 5 uploads
            if count % 5 == 0:
                save_uploaded(uploaded)

        except FloodWaitError as e:
            print(f"⏳ Rate limit hit: waiting {e.seconds}s")
            await asyncio.sleep(e.seconds)
        except Exception as e:
            print(f"⚠️ Error uploading {filename}: {e}")

    return count

async def main():
    uploaded = load_uploaded()
    print(f"🚀 Starting upload to {destination_chat}")
    total_uploaded = 0

    # Upload photos
    total_uploaded += await upload_files_from(photo_dir, uploaded, caption_prefix="📸 Photo: ")

    # Upload videos
    total_uploaded += await upload_files_from(video_dir, uploaded, caption_prefix="🎬 Video: ")

    save_uploaded(uploaded)
    print(f"✅ Upload complete. Total files uploaded: {total_uploaded}")

if __name__ == "__main__":
    with client:
        client.loop.run_until_complete(main())
