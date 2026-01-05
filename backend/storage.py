import os
import boto3
from botocore.config import Config
from dotenv import load_dotenv

load_dotenv()

R2_ENDPOINT_URL = os.getenv("R2_ENDPOINT_URL")
R2_ACCESS_KEY_ID = os.getenv("R2_ACCESS_KEY_ID")
R2_SECRET_ACCESS_KEY = os.getenv("R2_SECRET_ACCESS_KEY")
R2_BUCKET_NAME = os.getenv("R2_BUCKET_NAME")

def get_r2_client():
    return boto3.client(
        's3',
        endpoint_url=R2_ENDPOINT_URL,
        aws_access_key_id=R2_ACCESS_KEY_ID,
        aws_secret_access_key=R2_SECRET_ACCESS_KEY,
        config=Config(signature_version='s3v4'),
        region_name='auto'  # Cloudflare R2 তে region 'auto' দিলেই হয়
    )

def upload_file_to_r2(file_path, object_name):
    """
    লোকাল ফাইল R2 তে আপলোড করবে
    """
    try:
        client = get_r2_client()
        client.upload_file(file_path, R2_BUCKET_NAME, object_name)
        print(f"✅ Uploaded to R2: {object_name}")
        return True
    except Exception as e:
        print(f"❌ R2 Upload Failed: {e}")
        return False

def get_presigned_url(object_name, expiration=3600):
    """
    ফাইল দেখার জন্য ১ ঘন্টার মেয়াদী ডাউনলোড লিংক তৈরি করবে
    """
    try:
        client = get_r2_client()
        url = client.generate_presigned_url(
            'get_object',
            Params={'Bucket': R2_BUCKET_NAME, 'Key': object_name},
            ExpiresIn=expiration
        )
        return url
    except Exception as e:
        print(f"❌ R2 Link Gen Failed: {e}")
        return None