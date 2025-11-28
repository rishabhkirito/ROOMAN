import streamlit as st
import google.generativeai as genai
import json
import os
from datetime import datetime
import tempfile
import time
from dotenv import load_dotenv
import asyncio
import edge_tts

# Load environment variables
load_dotenv()

# --- Constants ---
DB_FILE = "call_db.json"

# --- Helper Functions ---

def init_gemini(api_key):
    """Configures the Gemini API."""
    genai.configure(api_key=api_key)

def process_audio_with_flash(audio_path, api_key):
    """Uploads audio to Gemini 2.0 Flash and gets a JSON response."""
    try:
        init_gemini(api_key)
        
        # Upload the file
        myfile = genai.upload_file(audio_path)
        
        # Initialize model
        model = genai.GenerativeModel("gemini-2.0-flash")
        
        # Prompt
        prompt = """
        You are a helpful corporate receptionist. Listen to this audio.
        Return a STRICT JSON object with exactly two fields: 
        1. 'user_transcript': The exact transcription of what the user said.
        2. 'ai_response': A polite, professional response from you as the receptionist.
        
        Example format:
        {
            "user_transcript": "Hello, I need to speak to HR.",
            "ai_response": "Certainly. I can connect you to the Human Resources department. Please hold for a moment."
        }
        """
        
        # Generate content
        result = model.generate_content([myfile, prompt])
        
        # Parse JSON
        # Clean up potential markdown code blocks
        text_response = result.text.strip()
        if text_response.startswith("```json"):
            text_response = text_response[7:-3]
        elif text_response.startswith("```"):
            text_response = text_response[3:-3]
            
        return json.loads(text_response)
        
    except Exception as e:
        return {"error": str(e)}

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

def text_to_speech(text):
    """Converts text to audio using EdgeTTS (faster than gTTS)."""
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as fp:
            output_path = fp.name
        
        asyncio.run(generate_edge_tts(text, output_path))
        return output_path
    except Exception as e:
        st.error(f"TTS Error: {e}")
        return None

# --- Streamlit UI ---

def main():
    st.set_page_config(page_title="Real-Time Receptionist", layout="wide")
    st.title("⚡ Real-Time Receptionist (Gemini 2.0 Flash + EdgeTTS)")

    # Sidebar for API Key
    with st.sidebar:
        env_api_key = os.getenv("GEMINI_API_KEY")
        if env_api_key:
            st.success("API Key loaded from .env")
            api_key = env_api_key
        else:
            api_key = st.text_input("Gemini API Key", type="password")
            
        st.markdown("---")
        st.markdown("**Note:** Uses `gemini-2.0-flash` for intelligence and `EdgeTTS` for fast audio.")

    col1, col2 = st.columns([1, 1])

    with col1:
        st.header("🎤 Call Interface")
        
        if not api_key:
            st.warning("Please enter your Gemini API Key in the sidebar or .env file to proceed.")
        else:
            audio_value = st.audio_input("Record your message")
            
            if audio_value:
                # Save to temp file
                with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp_audio:
                    tmp_audio.write(audio_value.read())
                    tmp_audio_path = tmp_audio.name
                
                st.info("Processing with Gemini Flash...")
                
                # Process
                start_time = time.time()
                response_data = process_audio_with_flash(tmp_audio_path, api_key)
                end_time = time.time()
                
                if "error" in response_data:
                    st.error(f"Error: {response_data['error']}")
                else:
                    # Save to DB
                    save_to_db(response_data)
                    
                    # Generate Audio Response
                    audio_response_path = text_to_speech(response_data["ai_response"])
                    
                    # Display Results
                    st.success(f"Processed in {end_time - start_time:.2f}s")
                    
                    st.subheader("Transcript")
                    st.write(f"**User:** {response_data['user_transcript']}")
                    
                    st.subheader("Response")
                    st.write(f"**AI:** {response_data['ai_response']}")
                    
                    if audio_response_path:
                        st.audio(audio_response_path, format='audio/mp3', autoplay=True)

    with col2:
        st.header("📜 Live Call Log")
        
        if st.button("Refresh Logs"):
            st.rerun()
            
        if os.path.exists(DB_FILE):
            with open(DB_FILE, 'r') as f:
                try:
                    logs = json.load(f)
                    for log in reversed(logs):
                        with st.container(border=True):
                            st.caption(log.get("timestamp", ""))
                            st.markdown(f"**User:** {log.get('user_transcript', 'N/A')}")
                            st.markdown(f"**AI:** {log.get('ai_response', 'N/A')}")
                except:
                    st.error("Error reading database.")
        else:
            st.info("No calls recorded yet.")

if __name__ == "__main__":
    main()
