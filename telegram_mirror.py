import os
import re
import json
import asyncio
from telethon import TelegramClient, events
from telethon.errors import FloodWaitError
from dotenv import load_dotenv

load_dotenv()

api_id = int(os.getenv("API_ID"))
api_hash = os.getenv("API_HASH")
source_channel = os.getenv("SOURCE_CHANNEL")
destination_chat = os.getenv("DESTINATION_CHAT")
download_path = os.getenv("DOWNLOAD_PATH", "./downloads")
hashtag_name = os.getenv("HASHTAG_CHANNEL", "#my_channel")
sync_interval = int(os.getenv("SYNC_INTERVAL", "30"))

photo_dir = os.path.join(download_path, "photos")
video_dir = os.path.join(download_path, "videos")
os.makedirs(photo_dir, exist_ok=True)
os.makedirs(video_dir, exist_ok=True)
db_file = os.path.join(download_path, "uploaded.json")

client = TelegramClient("session", api_id, api_hash)

def load_uploaded():
    if os.path.exists(db_file):
        with open(db_file, "r") as f:
            return set(json.load(f))
    return set()

def save_uploaded(uploaded):
    with open(db_file, "w") as f:
        json.dump(list(uploaded), f, indent=2)

uploaded = load_uploaded()
queue = asyncio.Queue()

# --- Text sanitizer ---
def sanitize_caption(text: str | None) -> str:
    if not text:
        return ""
    # Replace @something with #my_channel_name
    return re.sub(r"@\w+", hashtag_name, text)

async def downloader():
    print(f"📥 Watching {source_channel} for new posts...")
    async for message in client.iter_messages(source_channel, reverse=True):
        if not message.media:
            continue
        if message.id in uploaded:
            continue

        # Determine type
        folder = photo_dir if message.photo else video_dir
        file_path = os.path.join(folder, f"{message.id}.jpg" if message.photo else f"{message.id}.mp4")

        if os.path.exists(file_path):
            uploaded.add(message.id)
            continue

        try:
            await message.download_media(file=file_path)
            await queue.put((file_path, sanitize_caption(message.text)))
            print(f"⬇️  Downloaded: {file_path}")
        except Exception as e:
            print(f"⚠️ Download error: {e}")

    # Keep listening for new messages
    @client.on(events.NewMessage(chats=source_channel))
    async def handler(event):
        msg = event.message
        if not msg.media:
            return
        folder = photo_dir if msg.photo else video_dir
        file_path = os.path.join(folder, f"{msg.id}.jpg" if msg.photo else f"{msg.id}.mp4")
        await msg.download_media(file=file_path)
        await queue.put((file_path, sanitize_caption(msg.text)))
        print(f"📩 New post: {file_path}")

async def uploader():
    print(f"📤 Ready to upload to {destination_chat}")
    while True:
        file_path, caption = await queue.get()
        if file_path in uploaded:
            queue.task_done()
            continue
        try:
            await client.send_file(destination_chat, file_path, caption=caption)
            uploaded.add(file_path)
            save_uploaded(uploaded)
            print(f"✅ Uploaded: {file_path}")
        except FloodWaitError as e:
            print(f"⏳ FloodWait: sleeping {e.seconds}s")
            await asyncio.sleep(e.seconds)
            await queue.put((file_path, caption))  # retry
        except Exception as e:
            print(f"⚠️ Upload error: {e}")
        finally:
            queue.task_done()

async def main():
    await client.start()
    asyncio.create_task(downloader())
    asyncio.create_task(uploader())

    while True:
        await asyncio.sleep(sync_interval)

if __name__ == "__main__":
    with client:
        client.loop.run_until_complete(main())
