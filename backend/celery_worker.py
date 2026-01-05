import os
from celery import Celery
from dotenv import load_dotenv

load_dotenv()

# ১. এনভায়রনমেন্ট থেকে Redis URL নেওয়া হচ্ছে
# Railway তে থাকলে অটোমেটিক আসল URL পাবে, আর পিসিতে থাকলে লোকালহোস্ট পাবে
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

print(f"🔗 Connecting to Redis at: {REDIS_URL}") # লগে দেখার জন্য

# ২. Celery কনফিগারেশন
celery_app = Celery(
    "worker",
    broker=REDIS_URL,
    backend=REDIS_URL
)

# ৩. টাস্ক ফাংশন ইম্পোর্ট (Circular import এড়াতে ভেতরে ইম্পোর্ট)
# আপনার services.py ফাইল থেকে ফাংশনগুলো কল হবে
from services import extract_audio, transcribe_audio, translate_text, text_to_speech, merge_audio_video, generate_srt, upload_file_to_r2

@celery_app.task(bind=True)
def process_video_task(self, video_path, target_lang, voice_name, job_id, add_subtitles=False):
    try:
        print(f"[{job_id}] 1. Processing started for {target_lang}")
        
        # Temp paths setup
        base_name = os.path.splitext(video_path)[0]
        audio_path = f"{base_name}_audio.wav"
        translated_audio_path = f"{base_name}_translated.mp3"
        final_output_path = f"{base_name}_final.mp4"
        srt_path = f"{base_name}.srt"

        # Step 2: Extract Audio
        extract_audio(video_path, audio_path)

        # Step 3: Transcribe
        segments = transcribe_audio(audio_path)
        original_text = " ".join([seg.text for seg in segments]) # segments এখন অবজেক্ট, ডিকশনারি নয় (আমরা services.py তে ফিক্স করেছি)

        # Step 4: Translate Text
        translated_text = translate_text(original_text, target_lang)

        # Step 5: TTS
        text_to_speech(translated_text, voice_name, translated_audio_path)
        
        # Step 6: Generate Subtitles (Optional)
        subtitle_file = None
        if add_subtitles:
            # সাবটাইটেল জেনারেট করা (translated text এর ওপর ভিত্তি করে বা আলাদা লজিক থাকলে সেটা)
            # আপাতত আমরা existing segments দিয়ে srt বানাচ্ছি (ডেমো)
            generate_srt(segments, srt_path)
            subtitle_file = srt_path

        # Step 7: Merge
        merge_audio_video(video_path, translated_audio_path, final_output_path, subtitle_file)

        # Step 8: Upload to R2
        r2_key = f"processed/{job_id}.mp4"
        upload_success = upload_file_to_r2(final_output_path, r2_key)

        if not upload_success:
             raise Exception("Failed to upload to R2 storage")
        
        # Cleanup
        for f in [video_path, audio_path, translated_audio_path, final_output_path, srt_path]:
            if f and os.path.exists(f):
                os.remove(f)

        return {"status": "completed", "r2_key": r2_key}

    except Exception as e:
        print(f"Error in worker: {e}")
        return {"status": "failed", "error": str(e)}