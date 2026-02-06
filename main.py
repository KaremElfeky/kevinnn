import asyncio
import base64
import json
import websockets
import os
from dotenv import load_dotenv
from functions import FUNCTION_MAP

load_dotenv()

def sts_connect():
    api_key = os.getenv("API_KEY")
    if not api_key:
        raise Exception("API_KEY not found")
    # Connect to Deepgram Agent API
    return websockets.connect(
        "wss://agent.deepgram.com/v1/agent/converse",
        subprotocols=["token", api_key]
    )

def load_config():
    with open("config.json", "r") as f:
        return json.load(f)

async def handle_barge_in(decoded, twilio_ws, streamsid):
    if decoded["type"] == "UserStartedSpeaking":
        clear_message = {
            "event": "clear",
            "streamSid": streamsid
        }
        await twilio_ws.send(json.dumps(clear_message))

def execute_function_call(func_name, arguments):
    if func_name in FUNCTION_MAP:
        result = FUNCTION_MAP[func_name](**arguments)
        print(f"Function call result: {result}")
        return result
    else:
        result = {"error": f"Unknown function: {func_name}"}
        print(result)
        return result

def create_function_call_response(func_id, func_name, result):
    return {
        "type": "FunctionCallResponse",
        "id": func_id,
        "name": func_name,
        "content": json.dumps(result)
    }

async def handle_function_call_request(decoded, sts_ws):
    try:
        # Deepgram Agent API sends a list of functions
        for function_call in decoded["functions"]:
            func_name = function_call["name"]
            func_id = function_call["id"]
            arguments = json.loads(function_call["arguments"])

            print(f"Function call: {func_name} (ID: {func_id})")

            result = execute_function_call(func_name, arguments)

            function_result = create_function_call_response(func_id, func_name, result)
            await sts_ws.send(json.dumps(function_result))

    except Exception as e:
        print(f"Error calling function: {e}")

async def handle_text_message(decoded, twilio_ws, sts_ws, streamsid):
    await handle_barge_in(decoded, twilio_ws, streamsid)
    if decoded["type"] == "FunctionCallRequest":
        await handle_function_call_request(decoded, sts_ws)

async def sts_sender(sts_ws, audio_queue):
    while True:
        chunk = await audio_queue.get()
        await sts_ws.send(chunk)

async def sts_receiver(sts_ws, twilio_ws, streamsid_queue):
    streamsid = await streamsid_queue.get()
    
    async for message in sts_ws:
        if isinstance(message, str):
            decoded = json.loads(message)
            await handle_text_message(decoded, twilio_ws, sts_ws, streamsid)
            continue

        # Handle Audio (Binary)
        media_message = {
            "event": "media",
            "streamSid": streamsid,
            "media": {"payload": base64.b64encode(message).decode("ascii")}
        }
        await twilio_ws.send(json.dumps(media_message))

async def twilio_receiver(twilio_ws, audio_queue, streamsid_queue):
    BUFFER_SIZE = 20 * 160
    inbuffer = bytearray(b"")

    async for message in twilio_ws:
        try:
            data = json.loads(message)
            event = data["event"]

            if event == "start":
                pass
            elif event == "connected":
                continue
            elif event == "media":
                media = data["media"]
                chunk = base64.b64decode(media["payload"])
                if media["track"] == "inbound":
                    inbuffer.extend(chunk)
            elif event == "stop":
                break

            while len(inbuffer) >= BUFFER_SIZE:
                chunk = inbuffer[:BUFFER_SIZE]
                audio_queue.put_nowait(chunk)
                inbuffer = inbuffer[BUFFER_SIZE:]
        except:
            break

async def twilio_handler(twilio_ws):
    audio_queue = asyncio.Queue()
    streamsid_queue = asyncio.Queue()

    # --- CRITICAL: Wait for Twilio START event first ---
    print("Waiting for call to start...")
    first_message = await twilio_ws.recv()
    start_data = json.loads(first_message)
    
    owner_name = "Unknown"
    owner_phone = "Unknown"
    owner_address = "Unknown"

    if start_data['event'] == 'start':
        print(f"Incoming Stream SID: {start_data['start']['streamSid']}")
        streamsid_queue.put_nowait(start_data['start']['streamSid'])
        
        # Extract custom parameters passed from dialer.py -> TwiML -> Here
        custom_params = start_data['start'].get('customParameters', {})
        owner_name = custom_params.get('owner_name', 'Unknown')
        owner_phone = custom_params.get('owner_phone', 'Unknown')
        owner_address = custom_params.get('address', 'Unknown')
        
        print(f"🚀 CALL STARTED | Name: {owner_name} | Addr: {owner_address}")
    
    # Now connect to Deepgram with the injected context
    async with sts_connect() as sts_ws:
        config_message = load_config()
        
        # Inject Context
        sys_prompt = config_message["agent"]["think"]["prompt"]
        
        # LOGIC: Check if name is "Unknown" OR Empty (Handles Inbound calls robustly)
        if not owner_name or owner_name == "Unknown":
            injected_context = (
                f"\n\n### INBOUND CALL CONTEXT:\n"
                f"You are receiving an inbound call. You DO NOT know the caller's name or property address yet.\n"
                f"Instead of saying 'Hi [Name]', answer with: 'Thanks for calling Prime Home Buyers, this is Kevin. Who am I speaking with?'\n"
                f"Once they give their address, ask the qualification questions."
            )
        else:
            # Outbound Call (We know who they are)
            injected_context = f"\n\n### OUTBOUND CALL CONTEXT:\nName: {owner_name}\nPhone: {owner_phone}\nAddress: {owner_address}"

        config_message["agent"]["think"]["prompt"] = sys_prompt + injected_context
        
        await sts_ws.send(json.dumps(config_message))

        await asyncio.wait([
            asyncio.ensure_future(sts_sender(sts_ws, audio_queue)),
            asyncio.ensure_future(sts_receiver(sts_ws, twilio_ws, streamsid_queue)),
            asyncio.ensure_future(twilio_receiver(twilio_ws, audio_queue, streamsid_queue))
        ])

async def main():
    async with websockets.serve(twilio_handler, "localhost", 5000):
        print("Server started on port 5000")
        await asyncio.Future() # Run forever

if __name__ == "__main__":
    asyncio.run(main())