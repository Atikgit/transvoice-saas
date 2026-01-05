import os
import shutil
import uuid
from fastapi import FastAPI, UploadFile, File, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from dotenv import load_dotenv
from storage import get_presigned_url

# Firebase Admin Imports
import firebase
from firebase_admin import auth
from celery.result import AsyncResult
from celery_worker import process_video_task, celery_app
from storage import get_presigned_url

load_dotenv()

# ১. Firebase Admin Initialize করা
# if not firebase_admin._apps:
  #  cred = credentials.Certificate("serviceAccountKey.json") # আপনার JSON ফাইলের নাম
  #  firebase_admin.initialize_app(cred)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",  # আপনার লোকাল ফ্রন্টএন্ড
        "https://transvoice-saas.vercel.app" # (ভবিষ্যতে যখন Vercel এ দেবেন)
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs("temp", exist_ok=True)

# ২. সিকিউরিটি ফাংশন: টোকেন চেক করা
async def verify_user(authorization: str = Header(...)):
    try:
        # "Bearer <token>" থেকে শুধু টোকেন অংশটি নেওয়া
        token = authorization.split(" ")[1]
        decoded_token = auth.verify_id_token(token)
        uid = decoded_token['uid']
        return uid # ইউজারের ইউনিক আইডি রিটার্ন করবে
    except Exception as e:
        raise HTTPException(status_code=401, detail="Invalid Authentication Token")

# ৩. API Endpoint এ সিকিউরিটি বসানো
@app.post("/translate-video/")
async def translate_video_endpoint(
    file: UploadFile = File(...), 
    target_lang: str = "Spanish",
    voice: str = "alloy",
    add_subtitles: bool = False,
    user_id: str = Depends(verify_user) # এই লাইনের কারণে লগইন ছাড়া কাজ করবে না
):
    print(f"User {user_id} requested a translation.") # কনসোলে ইউজারের আইডি দেখাবে
    
    job_id = str(uuid.uuid4())
    base_dir = os.getcwd()
    input_video_path = os.path.join(base_dir, "temp", f"{job_id}_input.mp4")

    try:
        with open(input_video_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

    task = process_video_task.delay(input_video_path, target_lang, voice, job_id, add_subtitles)

    return {
        "message": "Video processing started",
        "task_id": task.id,
        "job_id": job_id,
        "status_url": f"/status/{task.id}"
    }

# বাকি সব এন্ডপয়েন্ট (status, download) আগের মতোই থাকবে...
# তবে প্রোডাকশনে download এর আগেও verify_user দেওয়া উচিত।
@app.get("/status/{task_id}")
def get_status(task_id: str):
    # ... আগের কোড ...
    task_result = AsyncResult(task_id, app=celery_app)
    response = {"task_id": task_id, "status": task_result.status}
    if task_result.status == "SUCCESS":
        result_data = task_result.result

        # যদি সাকসেস হয়, তবে R2 লিংক জেনারেট করো
        if isinstance(result_data, dict) and "r2_key" in result_data:
             r2_key = result_data["r2_key"]
             # Cloudflare থেকে ডাউনলোড লিংক তৈরি
             download_url = get_presigned_url(r2_key)
             response["download_url"] = download_url
             response["status"] = "SUCCESS" # স্ট্যাটাস আপডেট

        elif isinstance(result_data, dict) and "error" in result_data:
             # যদি ওয়ার্কার ফেইল করে, তাহলে আসল এরর দেখান
             response["status"] = "FAILURE"
             response["error"] = result_data["error"]

        else:
             response["status"] = "FAILURE"
             response["error"] = "Output key missing in worker result"
    
    elif task_result.status == "FAILURE":
        response["error"] = str(task_result.result)
    
    return response