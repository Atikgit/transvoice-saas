import os
import subprocess
from openai import OpenAI
from pathlib import Path
from dotenv import load_dotenv

# ১. অটোমেটিক ভাবে .env ফাইলের সঠিক লোকেশন খুঁজে বের করা
# এই ফাইলের (services.py) ফোল্ডারেই .env আছে বলে ধরে নেওয়া হচ্ছে
current_dir = Path(__file__).resolve().parent
env_path = current_dir / ".env"
load_dotenv(dotenv_path=env_path)

# ২. API Key চেক করা (টার্মিনালে প্রিন্ট হবে)
api_key = os.getenv("OPENAI_API_KEY")

if not api_key:
    # যদি কী না পাওয়া যায়, তাহলে এরর দিয়ে থামিয়ে দেবে
    print(f"❌ ERROR: OpenAI API Key not found!")
    print(f"Looking for .env file at: {env_path}")
    client = None
else:
    print("✅ OpenAI API Key loaded successfully.")
    client = OpenAI(api_key=api_key)

# 1. Extract Audio from Video using FFmpeg
def extract_audio(video_path, output_audio_path):
    # FFmpeg কমান্ড (উইন্ডোজের জন্য পাথ সমস্যা এড়াতে shell=True দেওয়া যেতে পারে যদি দরকার হয়)
    command = [
        "ffmpeg", "-i", video_path, "-q:a", "0", "-map", "a", output_audio_path, "-y"
    ]
    subprocess.run(command, check=True)

# 2. Transcribe Audio (Speech to Text) - Whisper
def transcribe_audio(audio_path):
    if not client:
        raise ValueError("OpenAI API Key is missing. Check backend logs.")
        
    with open(audio_path, "rb") as audio_file:
        transcript = client.audio.transcriptions.create(
            model="whisper-1", 
            file=audio_file
        )
    return transcript.text

# 3. Translate Text - GPT-4o-mini
def translate_text(text, target_language="Spanish"):
    if not client:
        raise ValueError("OpenAI API Key is missing.")

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "You are a professional translator."},
            {"role": "user", "content": f"Translate this text to {target_language}: {text}"}
        ]
    )
    return response.choices[0].message.content

# 4. Generate Audio (Text to Speech) - OpenAI TTS
def generate_audio(text, output_path, voice="alloy"):
    if not client:
        raise ValueError("OpenAI API Key is missing.")

    response = client.audio.speech.create(
        model="tts-1",
        voice=voice,
        input=text
    )
    response.stream_to_file(output_path)

# 5. Merge New Audio with Video
def merge_audio_video(video_path, new_audio_path, output_path, subtitle_path=None):
    inputs = ["ffmpeg", "-i", video_path, "-i", new_audio_path]

    # ভিডিও ফিল্টার চেইন
    filter_complex = ""
    
    # যদি সাবটাইটেল থাকে
    if subtitle_path:
        subtitle_path = subtitle_path.replace("\\", "/").replace(":", "\\:")
        filter_complex = f"subtitles='{subtitle_path}':force_style='FontSize=14,PrimaryColour=&H00FFFFFF,BorderStyle=1'"

    command = inputs.copy()
    
    if subtitle_path:
        # সাবটাইটেল থাকলে রি-এনকোড করতে হবে (slow but works)
        command += ["-vf", filter_complex, "-c:v", "libx264", "-c:a", "aac", "-map", "0:v:0", "-map", "1:a:0", "-shortest", output_path, "-y"]
    else:
        # সাবটাইটেল না থাকলে শুধু কপি (fast)
        command += ["-c:v", "copy", "-map", "0:v:0", "-map", "1:a:0", "-shortest", output_path, "-y"]

    print(f"Running FFmpeg: {' '.join(command)}")
    subprocess.run(command, check=True)

# Whisper Timestamp কে SRT ফরম্যাটে কনভার্ট করার হেল্পার
def format_timestamp(seconds: float):
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds - int(seconds)) * 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"

# SRT ফাইল জেনারেট করা
def generate_srt(segments, output_path):
    with open(output_path, "w", encoding="utf-8") as srt_file:
        for i, segment in enumerate(segments):
            # ফিক্স: ডিকশনারি সিনট্যাক্স (['start']) বাদ দিয়ে ডট সিনট্যাক্স (.start) ব্যবহার করা হলো
            # কারণ OpenAI এর নতুন লাইব্রেরি অবজেক্ট রিটার্ন করে
            
            # সেফটি চেক: যদি অবজেক্ট হয় তবে ডট, আর যদি ডিকশনারি হয় তবে ব্র্যাকেট
            if isinstance(segment, dict):
                start = format_timestamp(segment['start'])
                end = format_timestamp(segment['end'])
                text = segment['text'].strip()
            else:
                start = format_timestamp(segment.start)
                end = format_timestamp(segment.end)
                text = segment.text.strip()
            
            srt_file.write(f"{i + 1}\n")
            srt_file.write(f"{start} --> {end}\n")
            srt_file.write(f"{text}\n\n")

# Whisper Transcribe আপডেট (Timestamp সহ ডাটা পাওয়ার জন্য)
def transcribe_audio_verbose(audio_path):
    if not client:
        raise ValueError("OpenAI API Key is missing.")
        
    with open(audio_path, "rb") as audio_file:
        # verbose_json ফরম্যাটে আমরা টাইমস্ট্যাম্প পাবো
        transcript = client.audio.transcriptions.create(
            model="whisper-1", 
            file=audio_file,
            response_format="verbose_json" 
        )
    return transcript # পুরো অবজেক্ট রিটার্ন করছি, শুধু টেক্সট না    