import os
from celery import Celery
from dotenv import load_dotenv
from storage import upload_file_to_r2
from services import extract_audio, transcribe_audio, transcribe_audio_verbose, translate_text, generate_audio, merge_audio_video, generate_srt

load_dotenv()

# Celery কনফিগারেশন
celery_app = Celery(
    "video_translator",
    broker="redis://localhost:6379/0",
    backend="redis://localhost:6379/0"
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    broker_connection_retry_on_startup=True,
)

@celery_app.task(name="process_video_task")
def process_video_task(input_video_path, target_lang, voice, job_id, add_subtitles=False):
    # লক্ষ্য করুন: এখানে 'voice' প্যারামিটারটি অবশ্যই থাকতে হবে
    
    audio_path = f"temp/{job_id}_audio.mp3"
    translated_audio_path = f"temp/{job_id}_trans_audio.mp3"
    srt_path = f"temp/{job_id}.srt"
    final_output_path = f"temp/{job_id}_output.mp4"
    r2_file_key = f"translated_videos/{job_id}.mp4"

    try:
        print(f"[{job_id}] 1. Extracting audio...")
        extract_audio(input_video_path, audio_path)

        print(f"[{job_id}] 2. Transcribing (Verbose)...")
        # Verbose মেথড কল করছি যাতে টাইমস্ট্যাম্প পাওয়া যায়
        transcript_obj = transcribe_audio_verbose(audio_path)
        original_text = transcript_obj.text
        
        # === SUBTITLE LOGIC ===
        if add_subtitles:
            print(f"[{job_id}] 2.5 Generating Subtitles...")
            # লক্ষ্য করুন: আমরা কিন্তু অরিজিনাল ভাষার সাবটাইটেল বানাচ্ছি না, 
            # ট্রান্সলেটেড ভাষার সাবটাইটেল বানালে আরও জটিল লজিক লাগে (Alignment)।
            # আপাতত MVP তে আমরা সোর্স ল্যাঙ্গুয়েজের ক্যাপশন দেখাচ্ছি অথবা 
            # আমরা শুধু ট্রান্সলেটেড টেক্সট ভয়েসে দিচ্ছি।
            
            # সিম্পলিসিটির জন্য: আপাতত আমরা Whisper এর অরিজিনাল টাইমস্ট্যাম্প দিয়ে SRT বানাচ্ছি।
            # (রিয়েল টাইম ট্রান্সলেটেড সাবটাইটেল জেনারেট করা বেশ অ্যাডভান্সড, পরবর্তী ধাপে দেখাবো)
            generate_srt(transcript_obj.segments, srt_path)
        
        print(f"[{job_id}] 3. Translating to {target_lang}...")
        translated_text = translate_text(original_text, target_lang)
        
        print(f"[{job_id}] 4. Generating AI Voice ({voice})...")
        # এখানে services.py এর generate_audio তে voice পাঠানো হচ্ছে
        generate_audio(translated_text, translated_audio_path, voice)
        
        print(f"[{job_id}] 5. Merging Video (Subtitles: {add_subtitles})...")
        
        # FFmpeg কমান্ড আপডেট (সাবটাইটেল সহ)
        if add_subtitles and os.path.exists(srt_path):
             # উইন্ডোজে FFmpeg এ সাবটাইটেল পাথ নিয়ে ঝামেলা হয়, তাই রিলেটিভ পাথ বা ফরওয়ার্ড স্ল্যাশ ব্যবহার করা ভালো
             # FFmpeg filter: subtitles=filename
             # উইন্ডোজের জন্য পাথ স্কেপ করা প্রয়োজন হতে পারে।
             srt_filename = os.path.basename(srt_path) # শুধু নাম নিচ্ছি, যাতে পাথ ইস্যু না হয়
             # তবে কমান্ড রান করার সময় cwd (current working directory) 'temp' ফোল্ডার হতে হবে অথবা অ্যাবসোলিউট পাথ দিতে হবে
             
             # আমরা merge_audio_video ফাংশনটি আপডেট না করে এখানেই subprocess চালাতে পারি
             # অথবা services.py তে আপডেট করতে পারি। 
             # সহজ সমাধানের জন্য services.py তে merge ফাংশন আপডেট করাই ভালো (নিচে দেখুন)
             merge_audio_video(input_video_path, translated_audio_path, final_output_path, subtitle_path=srt_path)
        else:
             merge_audio_video(input_video_path, translated_audio_path, final_output_path)
        
        print(f"[{job_id}] 6. Uploading to Cloud Storage...")
        upload_success = upload_file_to_r2(final_output_path, r2_file_key)
        
        if not upload_success:
             raise Exception("Failed to upload to R2 storage")

        # Cleanup
        for f in [input_video_path, audio_path, translated_audio_path, final_output_path, srt_path]:
            if os.path.exists(f):
                os.remove(f)
            
        return {"status": "completed", "r2_key": r2_file_key}
    
    except Exception as e:
        print(f"Error in worker: {e}")
        return {"status": "failed", "error": str(e)}