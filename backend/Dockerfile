# ১. আমরা পাইথন ৩.১০ ব্যবহার করব
FROM python:3.10-slim

# ২. সিস্টেম আপডেট করে জোরপূর্বক FFmpeg ইন্সটল করব
RUN apt-get update && \
    apt-get install -y ffmpeg && \
    rm -rf /var/lib/apt/lists/*

# ৩. কাজের ফোল্ডার সেট করছি
WORKDIR /app

# ৪. লাইব্রেরিগুলো ইন্সটল করছি
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ৫. আপনার বাকি সব কোড কপি করছি
COPY . .

# ৬. Worker চালু করার ফাইনাল কমান্ড
CMD ["celery", "-A", "celery_worker.celery_app", "worker", "--loglevel=info", "--pool=solo"]