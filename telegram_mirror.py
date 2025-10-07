import os
import json
import asyncio
from telethon import TelegramClient
from telethon.errors import FloodWaitError
from dotenv import load_dotenv

# --- Load configuration ---
load_dotenv()

api_id = int(os.getenv("API_ID"))
api_hash = os.getenv("API_HASH")
source_channel = os.getenv("SOURCE_CHANNEL")
destination_chat = os.getenv("DESTINATION_CHAT")
download_path = os.getenv("DOWNLOAD_PATH", "./downloads")
sync_interval = int(os.getenv("SYNC_INTERVAL", 300))  # default 5 min

photo_dir = os.path.join(download_path, "photos")
video_dir = os.path.join(download_path, "videos")
os.makedirs(photo_dir, exist_ok=True)
os.makedirs(video_dir, exist_ok=True)

db_download = os.path.join(download_path, "downloaded.json")
db_upload = os.path.join(download_path, "uploaded.json")

# --- Init client ---
client = TelegramClient("session", api_id, api_hash)

def load_json(path):
    if os.path.exists(path):
        with open(path, "r") as f:
            return set(json.load(f))
    return set()

def save_json(path, data):
    with open(path, "w") as f:
        json.dump(list(data), f, indent=2)

async def download_new_media(downloaded):
    """Download new media from source channel."""
    new_files = []
    async for message in client.iter_messages(source_channel, reverse=True):
        msg_id = message.id
        if msg_id in downloaded:
            continue

        try:
            if message.photo:
                path = await message.download_media(photo_dir)
                print(f"📸 Downloaded photo → {path}")
                downloaded.add(msg_id)
                new_files.append(path)

            elif message.video:
                path = await message.download_media(video_dir)
                print(f"🎬 Downloaded video → {path}")
                downloaded.add(msg_id)
                new_files.append(path)

            elif message.document:
                mime = message.document.mime_type or ""
                name = message.document.attributes[0].file_name if message.document.attributes else ""
                ext = os.path.splitext(name)[1].lower()

                if any(x in mime for x in ["video", "mp4"]) or ext in [".mp4", ".mkv", ".mov", ".avi"]:
                    path = await message.download_media(video_dir)
                    print(f"📦 Downloaded document video → {path}")
                    downloaded.add(msg_id)
                    new_files.append(path)

        except FloodWaitError as e:
            print(f"⏳ Flood wait: sleeping {e.seconds}s")
            await asyncio.sleep(e.seconds)
        except Exception as e:
            print(f"⚠️ Error downloading message {msg_id}: {e}")

    if new_files:
        save_json(db_download, downloaded)
    return new_files

async def upload_files(files, uploaded):
    """Upload new files to destination chat."""
    count = 0
    for path in files:
        if path in uploaded or not os.path.isfile(path):
            continue
        try:
            print(f"📤 Uploading: {path}")
            await client.send_file(destination_chat, path)
            uploaded.add(path)
            count += 1

            # Save progress every few uploads
            if count % 5 == 0:
                save_json(db_upload, uploaded)

        except FloodWaitError as e:
            print(f"⏳ Flood wait during upload: sleeping {e.seconds}s")
            await asyncio.sleep(e.seconds)
        except Exception as e:
            print(f"⚠️ Error uploading {path}: {e}")

    if count:
        save_json(db_upload, uploaded)
    return count

async def mirror_once(downloaded, uploaded):
    """One full sync cycle."""
    print("🔁 Checking for new media...")
    new_files = await download_new_media(downloaded)
    if not new_files:
        print("✅ No new files found.")
        return 0
    uploaded_count = await upload_files(new_files, uploaded)
    print(f"✅ Uploaded {uploaded_count}/{len(new_files)} new files.")
    return uploaded_count

async def main():
    downloaded = load_json(db_download)
    uploaded = load_json(db_upload)
    print(f"🚀 Mirror started! Source: {source_channel} → Destination: {destination_chat}")

    while True:
        try:
            await mirror_once(downloaded, uploaded)
        except Exception as e:
            print(f"❌ Unexpected error: {e}")
        print(f"⏳ Waiting {sync_interval}s before next sync...\n")
        await asyncio.sleep(sync_interval)

if __name__ == "__main__":
    with client:
        client.loop.run_until_complete(main())
