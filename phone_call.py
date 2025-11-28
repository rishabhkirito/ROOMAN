import pyaudio
import wave
import numpy as np
import os
import json
import time
from datetime import datetime
import google.generativeai as genai
from dotenv import load_dotenv
import asyncio
import edge_tts
import pygame
import tempfile
import threading
import io

# Load environment variables
load_dotenv()

# --- Configuration ---
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
DB_FILE = "call_db.json"

# Audio Config
CHUNK = 1024
FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 44100
SILENCE_THRESHOLD = 500  # Adjust based on mic sensitivity
SILENCE_DURATION = 0.8   # Reduced for faster turn-taking

# --- Helper Functions ---

def init_gemini():
    if not GEMINI_API_KEY:
        print("ERROR: GEMINI_API_KEY not found in .env")
        return False
    genai.configure(api_key=GEMINI_API_KEY)
    return True

def save_to_db(data):
    """Appends the call data to the local JSON database."""
    if not os.path.exists(DB_FILE):
        with open(DB_FILE, 'w') as f:
            json.dump([], f)
            
    try:
        with open(DB_FILE, 'r') as f:
            db = json.load(f)
    except:
        db = []
        
    data["timestamp"] = datetime.now().isoformat()
    db.append(data)
    
    with open(DB_FILE, 'w') as f:
        json.dump(db, f, indent=4)

async def generate_edge_tts(text, output_path):
    communicate = edge_tts.Communicate(text, "en-US-AriaNeural")
    await communicate.save(output_path)

def play_audio(file_path):
    pygame.mixer.init()
    pygame.mixer.music.load(file_path)
    pygame.mixer.music.play()
    while pygame.mixer.music.get_busy():
        pygame.time.Clock().tick(10)
    pygame.mixer.quit()
    # os.remove(file_path) # Optional: keep for debugging

def process_audio_data(audio_bytes):
    print("Processing audio with Gemini 2.0 Flash...")
    try:
        model = genai.GenerativeModel("gemini-2.0-flash")
        
        prompt = """
        You are a helpful corporate receptionist. Listen to this audio.
        Return a STRICT JSON object with exactly two fields: 
        1. 'user_transcript': The exact transcription.
        2. 'ai_response': A polite, professional response.
        
        Example:
        {"user_transcript": "Hi", "ai_response": "Hello, how can I help?"}
        """
        
        # Pass inline audio data directly
        result = model.generate_content([
            {'mime_type': 'audio/wav', 'data': audio_bytes},
            prompt
        ])
        
        text_response = result.text.strip()
        if text_response.startswith("```json"):
            text_response = text_response[7:-3]
        elif text_response.startswith("```"):
            text_response = text_response[3:-3]
            
        data = json.loads(text_response)
        return data
        
    except Exception as e:
        print(f"Error processing audio: {e}")
        return None

# --- Main Loop ---

def main():
    if not init_gemini():
        return

    p = pyaudio.PyAudio()
    stream = p.open(format=FORMAT, channels=CHANNELS, rate=RATE, input=True, frames_per_buffer=CHUNK)

    print("\n" + "="*40)
    print("📞 RECEPTION AGENT IS LISTENING...")
    print("Speak into your microphone. Pause to receive a response.")
    print("Press Ctrl+C to exit.")
    print("="*40 + "\n")

    frames = []
    silent_chunks = 0
    is_speaking = False
    
    # Calculate chunks per second for silence duration
    chunks_per_second = RATE / CHUNK
    silence_chunks_threshold = int(SILENCE_DURATION * chunks_per_second)

    try:
        while True:
            data = stream.read(CHUNK)
            frames.append(data)
            
            # Convert audio data to integers
            audio_data = np.frombuffer(data, dtype=np.int16)
            volume = np.linalg.norm(audio_data)
            
            if volume > SILENCE_THRESHOLD:
                if not is_speaking:
                    print("🗣️  User speaking...", end="\r")
                    is_speaking = True
                silent_chunks = 0
            else:
                if is_speaking:
                    silent_chunks += 1
            
            # Check if silence duration exceeded
            if is_speaking and silent_chunks > silence_chunks_threshold:
                print("\nProcessing request...")
                is_speaking = False
                silent_chunks = 0
                
                # Create WAV bytes in memory
                with io.BytesIO() as wav_buffer:
                    wf = wave.open(wav_buffer, 'wb')
                    wf.setnchannels(CHANNELS)
                    wf.setsampwidth(p.get_sample_size(FORMAT))
                    wf.setframerate(RATE)
                    wf.writeframes(b''.join(frames))
                    wf.close()
                    wav_bytes = wav_buffer.getvalue()
                
                # Reset frames
                frames = []
                
                # Process
                start_time = time.time()
                result = process_audio_data(wav_bytes)
                
                if result:
                    print(f"👤 User: {result['user_transcript']}")
                    print(f"🤖 AI: {result['ai_response']}")
                    
                    # Log to DB IMMEDIATELY
                    save_to_db(result)
                    print("✅ Logged to DB")
                    
                    # Generate Audio
                    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as fp:
                        tts_path = fp.name
                    
                    asyncio.run(generate_edge_tts(result['ai_response'], tts_path))
                    
                    end_time = time.time()
                    print(f"⏱️  Latency: {end_time - start_time:.2f}s")
                    
                    # Play Audio
                    play_audio(tts_path)
                    
                    print("\n📞 Listening...\n")

    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        stream.stop_stream()
        stream.close()
        p.terminate()

if __name__ == "__main__":
    main()
