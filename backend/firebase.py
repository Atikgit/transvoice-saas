import os
import json
import firebase_admin
from firebase_admin import credentials, auth, storage

# Firebase App Initialize (যাতে বারবার ইনিশিয়ালাইজ না হয়)
if not firebase_admin._apps:
    # ১. লোকাল ডেভেলপমেন্ট (পিসিতে ফাইল খুঁজবে)
    if os.path.exists("serviceAccountKey.json"):
        cred = credentials.Certificate("serviceAccountKey.json")
        print("✅ Firebase loaded from local serviceAccountKey.json")
    
    # ২. প্রোডাকশন / রেলওয়ে সার্ভার (এনভায়রনমেন্ট ভেরিয়েবল খুঁজবে)
    elif os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON"):
        # JSON স্ট্রিং লোড করে ডিকশনারি বানানো হচ্ছে
        service_account_info = json.loads(os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON"))
        cred = credentials.Certificate(service_account_info)
        print("✅ Firebase loaded from Environment Variable")
        
    else:
        # যদি কিছুই না পায় তবে এরর দেবে
        raise Exception("❌ Firebase credentials not found! Please check serviceAccountKey.json or FIREBASE_SERVICE_ACCOUNT_JSON env var.")

    firebase_admin.initialize_app(cred)

# এক্সপোর্ট করা হচ্ছে যাতে অন্য ফাইলে ব্যবহার করা যায়
# উদাহরণ: from firebase import auth