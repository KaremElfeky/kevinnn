import json
import os
import csv
from datetime import datetime

# --- CONFIGURATION ---
QUALIFIED_DB_FILE = "qualified_leads.csv"
LOG_FILE = "call_results.csv"

# --- FUNCTION 1: SAVE LEAD ---
def save_lead(name, address, phone, email, ap, mv, listing, condition, occupancy, reason, callback, closing):
    """Saves a qualified lead."""
    headers = ["Name", "Address", "Phone", "Email", "AP", "MV", "Listing", "Condition", "Occupancy", "Reason", "Callback", "Closing"]
    file_exists = os.path.exists(QUALIFIED_DB_FILE)
    
    try:
        with open(QUALIFIED_DB_FILE, mode='a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            if not file_exists:
                writer.writerow(headers)
            writer.writerow([name, address, phone, email, ap, mv, listing, condition, occupancy, reason, callback, closing])
            
        print(f"✅ PERFECT LEAD SAVED: {address}")
        return {"status": "success", "message": "Lead saved successfully."}
    except Exception as e:
        print(f"❌ ERROR: {e}")
        return {"status": "error", "message": str(e)}

# --- FUNCTION 2: LOG OUTCOME ---
def log_call_outcome(status, phone, name, address, notes="", asking_price=""):
    """Logs every call result."""
    file_exists = os.path.exists(LOG_FILE)
    try:
        with open(LOG_FILE, mode='a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            if not file_exists:
                writer.writerow(["Timestamp", "Phone", "Name", "Status", "Address", "Notes", "AP"])
            
            writer.writerow([
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                phone, name, status, address, notes, asking_price
            ])
        print(f"📝 LOGGED: {status} for {name}")
        return {"status": "success", "message": "Logged. Ending call."}
    except Exception as e:
        print(f"❌ LOG ERROR: {e}")
        return {"status": "error"}

# --- MERGED FUNCTION MAP ---
FUNCTION_MAP = {
    'save_lead': save_lead,
    'log_call_outcome': log_call_outcome
}