import os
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

# --- Create directories ---
photo_dir = os.path.join(download_path, "photos")
video_dir = os.path.join(download_path, "videos")
os.makedirs(photo_dir, exist_ok=True)
os.makedirs(video_dir, exist_ok=True)

# --- Initialize client ---
client = TelegramClient("session", api_id, api_hash)

async def main():
    print(f"📥 Downloading media from {channel_username}...")
    count = 0

    async for message in client.iter_messages(channel_username, reverse=True):  # oldest first
        try:
            if message.photo:
                file_path = await message.download_media(photo_dir)
                print(f"📸 Photo → {file_path}")
                count += 1

            elif message.video:
                file_path = await message.download_media(video_dir)
                print(f"🎬 Video → {file_path}")
                count += 1

            elif message.document:
                # Check if it's a video file based on MIME type or extension
                mime = message.document.mime_type or ""
                name = message.document.attributes[0].file_name if message.document.attributes else ""
                ext = os.path.splitext(name)[1].lower()

                if any(x in mime for x in ["video", "mp4"]) or ext in [".mp4", ".mkv", ".mov", ".avi"]:
                    file_path = await message.download_media(video_dir)
                    print(f"📦 Document Video → {file_path}")
                    count += 1

        except FloodWaitError as e:
            print(f"⏳ FloodWaitError: Sleeping for {e.seconds}s")
            await asyncio.sleep(e.seconds)
        except Exception as e:
            print(f"⚠️ Error downloading message: {e}")

    print(f"✅ Done! Total files downloaded: {count}")

if __name__ == "__main__":
    with client:
        client.loop.run_until_complete(main())
