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
channel_username = os.getenv("CHANNEL_USERNAME")
download_path = os.getenv("DOWNLOAD_PATH", "./downloads")

# --- Directories ---
photo_dir = os.path.join(download_path, "photos")
video_dir = os.path.join(download_path, "videos")
os.makedirs(photo_dir, exist_ok=True)
os.makedirs(video_dir, exist_ok=True)

# --- Initialize client ---
client = TelegramClient("session", api_id, api_hash)

# --- Database file for progress tracking ---
db_file = os.path.join(download_path, "downloaded.json")

def load_downloaded():
    if os.path.exists(db_file):
        with open(db_file, "r") as f:
            return set(json.load(f))
    return set()

def save_downloaded(downloaded_set):
    with open(db_file, "w") as f:
        json.dump(list(downloaded_set), f, indent=2)

async def main():
    downloaded = load_downloaded()
    print(f"📦 Loaded {len(downloaded)} previously downloaded items.")

    count = 0
    async for message in client.iter_messages(channel_username, reverse=True):
        msg_id = message.id
        if msg_id in downloaded:
            continue  # Skip already downloaded files

        try:
            if message.photo:
                path = await message.download_media(photo_dir)
                print(f"📸 Photo → {path}")
                downloaded.add(msg_id)
                count += 1

            elif message.video:
                path = await message.download_media(video_dir)
                print(f"🎬 Video → {path}")
                downloaded.add(msg_id)
                count += 1

            elif message.document:
                mime = message.document.mime_type or ""
                name = message.document.attributes[0].file_name if message.document.attributes else ""
                ext = os.path.splitext(name)[1].lower()

                if any(x in mime for x in ["video", "mp4"]) or ext in [".mp4", ".mkv", ".mov", ".avi"]:
                    path = await message.download_media(video_dir)
                    print(f"📦 Document Video → {path}")
                    downloaded.add(msg_id)
                    count += 1

            # Save progress every 10 downloads
            if count % 10 == 0 and count > 0:
                save_downloaded(downloaded)

        except FloodWaitError as e:
            print(f"⏳ FloodWaitError: Sleeping for {e.seconds}s")
            await asyncio.sleep(e.seconds)
        except Exception as e:
            print(f"⚠️ Error downloading message {msg_id}: {e}")

    save_downloaded(downloaded)
    print(f"✅ Done! Total new files downloaded: {count}")

if __name__ == "__main__":
    with client:
        client.loop.run_until_complete(main())
