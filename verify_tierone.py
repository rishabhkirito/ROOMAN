import asyncio
import websockets
import json
import base64
import numpy as np

async def test_tierone_backend():
    uri = "ws://localhost:8000/ws/call/test_verifier"
    
    print(f"Connecting to {uri}...")
    try:
        async with websockets.connect(uri) as websocket:
            print("Connected!")
            
            # 1. Test Config
            print("Sending Config...")
            await websocket.send(json.dumps({
                "type": "config",
                "model": "gemini-2.0-flash-exp"
            }))
            # Give it a moment
            await asyncio.sleep(0.5)
            
            # 2. Test Short Audio (Should be ignored locally by backend filter)
            print("Sending Short Audio (< 1KB)...")
            short_audio = bytes([0] * 500)
            await websocket.send(short_audio)
            
            # Wait to ensure NO response
            try:
                response = await asyncio.wait_for(websocket.recv(), timeout=2.0)
                print(f"FAIL: Received response for short audio: {response}")
            except asyncio.TimeoutError:
                print("PASS: No response for short audio (Filtered).")
                
            # 3. Test Silence (Should be ignored by Prompt/Logic)
            print("Sending 1s Silence (> 1KB)...")
            # 44100 Hz * 2 bytes * 1 sec = ~88KB
            silence_audio = bytes([0] * 88000) 
            await websocket.send(silence_audio)
            
            # Wait to ensure NO response (or empty response handled)
            try:
                response = await asyncio.wait_for(websocket.recv(), timeout=5.0)
                data = json.loads(response)
                if data.get("type") == "audio":
                     print(f"FAIL: Received audio response for silence: {data.get('transcript')}")
                else:
                     print(f"Received: {response}")
            except asyncio.TimeoutError:
                print("PASS: No response for silence (Prompt/Logic worked).")
                
            print("\nVerification Complete!")
            
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(test_tierone_backend())
