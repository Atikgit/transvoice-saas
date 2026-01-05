import os
import subprocess
import boto3
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

# OpenAI Client Setup
client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

# R2 Storage Config
R2_ENDPOINT_URL = os.environ.get("R2_ENDPOINT_URL")
R2_ACCESS_KEY_ID = os.environ.get("R2_ACCESS_KEY_ID")
R2_SECRET_ACCESS_KEY = os.environ.get("R2_SECRET_ACCESS_KEY")
R2_BUCKET_NAME = os.environ.get("R2_BUCKET_NAME")

# 1. Extract Audio
def extract_audio(video_path, audio_path):
    # -y মানে overwrite, -vn মানে video বাদ
    command = ["ffmpeg", "-i", video_path, "-q:a", "0", "-map", "a", audio_path, "-y"]
    subprocess.run(command, check=True)

# 2. Transcribe (Whisper)
def transcribe_audio(audio_path):
    with open(audio_path, "rb") as audio_file:
        transcription = client.audio.transcriptions.create(
            model="whisper-1",
            file=audio_file,
            response_format="verbose_json",
            timestamp_granularities=["segment"]
        )
    return transcription.segments

# 3. Translate Text (GPT-4)
def translate_text(text, target_lang):
    response = client.chat.completions.create(
        model="gpt-4",
        messages=[
            {"role": "system", "content": f"You are a professional translator. Translate the following text to {target_lang}. Return ONLY the translated text, no explanation."},
            {"role": "user", "content": text}
        ]
    )
    return response.choices[0].message.content

# 4. Text to Speech (OpenAI TTS) - [এই ফাংশনটি মিসিং ছিল]
def text_to_speech(text, voice, output_path):
    response = client.audio.speech.create(
        model="tts-1",
        voice=voice, # alloy, echo, fable, onyx, nova, shimmer
        input=text
    )
    response.stream_to_file(output_path)

# 5. Generate SRT (Subtitles)
def generate_srt(segments, output_path):
    def format_timestamp(seconds):
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds - int(seconds)) * 1000)
        return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"

    with open(output_path, "w", encoding="utf-8") as srt_file:
        for i, segment in enumerate(segments):
            # Object vs Dict handling check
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

# 6. Merge Audio & Video (FFmpeg)
def merge_audio_video(video_path, new_audio_path, output_path, subtitle_path=None):
    inputs = ["ffmpeg", "-i", video_path, "-i", new_audio_path]
    filter_complex = ""
    
    if subtitle_path:
        # Windows/Linux path fix for FFmpeg
        subtitle_path = subtitle_path.replace("\\", "/").replace(":", "\\:")
        filter_complex = f"subtitles='{subtitle_path}':force_style='FontSize=24,PrimaryColour=&H00FFFFFF,BorderStyle=1'"

    command = inputs.copy()
    
    if subtitle_path:
        command += ["-vf", filter_complex, "-c:v", "libx264", "-c:a", "aac", "-map", "0:v:0", "-map", "1:a:0", "-shortest", output_path, "-y"]
    else:
        command += ["-c:v", "copy", "-c:a", "aac", "-map", "0:v:0", "-map", "1:a:0", "-shortest", output_path, "-y"]

    print(f"Running FFmpeg: {' '.join(command)}")
    subprocess.run(command, check=True)

# 7. Upload to R2 (Storage)
def upload_file_to_r2(file_path, object_name):
    try:
        s3 = boto3.client(
            's3',
            endpoint_url=R2_ENDPOINT_URL,
            aws_access_key_id=R2_ACCESS_KEY_ID,
            aws_secret_access_key=R2_SECRET_ACCESS_KEY
        )
        s3.upload_file(file_path, R2_BUCKET_NAME, object_name)
        print(f"✅ Uploaded to R2: {object_name}")
        return True
    except Exception as e:
        print(f"❌ R2 Upload Error: {e}")
        return False