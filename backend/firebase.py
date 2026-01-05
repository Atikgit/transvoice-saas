import os
import json
import firebase_admin
from firebase_admin import credentials, auth, storage
from dotenv import load_dotenv

# এনভায়রনমেন্ট ভেরিয়েবল লোড করা (লোকাল পিসির জন্য)
load_dotenv()

if not firebase_admin._apps:
    # ডিবাগিং প্রিন্ট (লগে দেখার জন্য)
    print("🔄 Attempting to initialize Firebase...")

    # ১. প্রথমে রেলওয়ে বা এনভায়রনমেন্ট ভেরিয়েবল চেক করবে
    firebase_json = os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON")
    
    if firebase_json:
        try:
            print("✅ Found FIREBASE_SERVICE_ACCOUNT_JSON env var")
            # JSON স্ট্রিং লোড করা
            service_account_info = json.loads(firebase_json)
            cred = credentials.Certificate(service_account_info)
        except json.JSONDecodeError as e:
            print(f"❌ JSON Error: {e}")
            raise e
    
    # ২. যদি এনভায়রনমেন্ট না থাকে, তখন লোকাল ফাইল খুঁজবে
    elif os.path.exists("serviceAccountKey.json"):
        print("✅ Found local serviceAccountKey.json")
        cred = credentials.Certificate("serviceAccountKey.json")
        
    else:
        # যদি কিছুই না পায়
        print("❌ Firebase credentials NOT found in ENV or Local file.")
        raise FileNotFoundError("Could not verify Firebase credentials. Check Railway Variables.")

    firebase_admin.initialize_app(cred)
    print("🚀 Firebase Initialized Successfully!")