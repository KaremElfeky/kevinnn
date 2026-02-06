import os
import csv
import time
import random
import sys
from urllib.parse import quote
from dotenv import load_dotenv
from twilio.rest import Client

# --- FORCE LOAD .ENV ---
# This ensures we look in the SAME directory as this script
script_dir = os.path.dirname(os.path.abspath(__file__))
env_path = os.path.join(script_dir, '.env')
load_dotenv(env_path)

print(f"📂 Looking for .env file at: {env_path}")
if os.path.exists(env_path):
    print("✅ Found .env file!")
else:
    print("❌ ERROR: .env file NOT found at that path.")
    print(f"   Files in this directory: {os.listdir(script_dir)}")
    sys.exit(1)

# --- CONFIGURATION ---
# PASTE YOUR TWIML BIN URL HERE
TWIML_URL = "https://handler.twilio.com/twiml/EHca30737025b2f4f5c57ca1a8e01663b6"

CSV_FILE = "contacts.csv"
csv_path = os.path.join(script_dir, CSV_FILE)

# --- TWILIO AUTHENTICATION ---
account_sid = os.getenv("TWILIO_ACCOUNT_SID")
auth_token = os.getenv("TWILIO_AUTH_TOKEN")
twilio_number = os.getenv("TWILIO_PHONE_NUMBER")

# Debugging Credentials (masking them for safety)
print(f"🔑 SID Found: {'Yes' if account_sid else 'No'}")
print(f"🔑 Token Found: {'Yes' if auth_token else 'No'}")
print(f"📞 Phone Found: {twilio_number}")

if not all([account_sid, auth_token, twilio_number]):
    print("❌ ERROR: Credentials are still missing inside the .env file.")
    print("Please ensure your .env file looks exactly like this:")
    print("TWILIO_ACCOUNT_SID=AC...")
    print("TWILIO_AUTH_TOKEN=...")
    print("TWILIO_PHONE_NUMBER=+1...")
    sys.exit(1)

try:
    client = Client(account_sid, auth_token)
except Exception as e:
    print(f"❌ ERROR: Twilio Client Failed: {e}")
    sys.exit(1)

def make_call(name, phone, address):
    print(f"📞 Dialing {name} ({phone})...")
    try:
        safe_name = quote(name)
        safe_address = quote(address)
        final_url = f"{TWIML_URL}?Name={safe_name}&Phone={phone}&Address={safe_address}"

        call = client.calls.create(
            to=phone,
            from_=twilio_number,
            url=final_url,
            record=True
        )
        print(f"✅ Call initiated: {call.sid}")
        return True
    except Exception as e:
        print(f"❌ Failed to dial {phone}: {e}")
        return False

def main():
    print("🚀 STARTING SHIFT...")
    
    if not os.path.exists(csv_path):
        print(f"❌ ERROR: {CSV_FILE} not found at {csv_path}")
        return

    with open(csv_path, 'r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        contacts = list(reader)

    print(f"📋 Loaded {len(contacts)} contacts.")

    for i, contact in enumerate(contacts):
        if 'Name' not in contact or 'Phone' not in contact:
            print(f"❌ ERROR Row {i+1}: Missing Name/Phone.")
            continue

        name = contact['Name']
        phone = contact['Phone']
        address = contact.get('Address', 'Unknown')
        
        if make_call(name, phone, address):
            sleep_time = random.randint(180, 300)
            print(f"⏳ Waiting {sleep_time}s...")
            time.sleep(sleep_time)
        else:
            time.sleep(10)

if __name__ == "__main__":
    main()