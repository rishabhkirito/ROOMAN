import os
import json
import base64
import asyncio
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
import google.generativeai as genai
from dotenv import load_dotenv
import edge_tts
import database
from datetime import datetime

# Load environment variables
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    print("ERROR: GEMINI_API_KEY not found in .env")
else:
    genai.configure(api_key=GEMINI_API_KEY)

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")
VOICE = "en-US-AriaNeural"

@app.get("/")
async def get():
    return HTMLResponse(open("static/index.html").read())

async def process_with_gemini(model_name, audio_bytes):
    """Sends audio to Gemini and returns text. Optimized for speed."""
    try:
        model = genai.GenerativeModel(model_name)
        
        # Ultra-concise prompt for speed
        prompt = """
        You are a super-intelligent, high-speed AI assistant.
        Listen to the audio.
        
        1. If silence/noise: Return {"user": "", "ai": ""}
        2. Otherwise: Return {"user": "transcription", "ai": "brief, witty response"}
        
        Keep responses under 1 sentence for speed.
        """
        
        result = await model.generate_content_async([
            {'mime_type': 'audio/wav', 'data': audio_bytes},
            prompt
        ])
        
        text_response = result.text.strip()
        if text_response.startswith("```json"):
            text_response = text_response[7:-3]
        elif text_response.startswith("```"):
            text_response = text_response[3:-3]
            
        return json.loads(text_response)
    except Exception as e:
        print(f"Gemini Error: {e}")
        return None

@app.websocket("/ws/call/{client_id}")
async def websocket_endpoint(websocket: WebSocket, client_id: str):
    await websocket.accept()
    session_id = f"sess_{client_id}_{int(datetime.now().timestamp())}"
    # Hardcode fastest model
    current_model = "gemini-2.0-flash-exp" 
    
    try:
        while True:
            message = await websocket.receive()
            
            if "bytes" in message:
                audio_bytes = message["bytes"]
                if len(audio_bytes) < 1000: continue

                print(f"Audio received: {len(audio_bytes)}b")
                start_time = datetime.now()
                
                # 1. Get Text from Gemini
                response_data = await process_with_gemini(current_model, audio_bytes)
                
                if response_data:
                    user_text = response_data.get("user", "")
                    ai_text = response_data.get("ai", "")
                    
                    if not user_text and not ai_text: continue

                    # Log User
                    asyncio.create_task(database.log_entry(session_id, current_model, "caller", user_text))
                    
                    # 2. Stream Audio Response
                    # Send transcript first so UI can show it
                    await websocket.send_json({
                        "type": "transcript",
                        "user": user_text,
                        "ai": ai_text
                    })

                    # Stream TTS Audio
                    communicate = edge_tts.Communicate(ai_text, VOICE)
                    async for chunk in communicate.stream():
                        if chunk["type"] == "audio":
                            # Send raw audio chunk
                            await websocket.send_json({
                                "type": "audio_chunk",
                                "data": base64.b64encode(chunk["data"]).decode('utf-8')
                            })
                    
                    # Log AI
                    asyncio.create_task(database.log_entry(session_id, current_model, "agent", ai_text))
                    
                    latency = (datetime.now() - start_time).total_seconds()
                    print(f"Streamed in {latency:.3f}s")
                else:
                    await websocket.send_json({"type": "error", "message": "Processing failed"})

    except WebSocketDisconnect:
        print(f"Client {client_id} disconnected")
    except Exception as e:
        print(f"Error: {e}")
        await websocket.send_json({"type": "error", "message": str(e)})

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
