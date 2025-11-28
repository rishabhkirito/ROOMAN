import streamlit as st
import json
import os
from datetime import datetime
from typing import Dict, Any
import speech_recognition as sr
from gtts import gTTS
import tempfile

# --- Constants ---
LOG_FILE = "call_logs.json"

# --- Agents ---

class TranscriptionAgent:
    """Simulates converting voice-to-text using SpeechRecognition."""
    def transcribe(self, audio_file_path: str) -> str:
        recognizer = sr.Recognizer()
        try:
            with sr.AudioFile(audio_file_path) as source:
                audio_data = recognizer.record(source)
                text = recognizer.recognize_google(audio_data)
                return text
        except sr.UnknownValueError:
            return "Could not understand audio"
        except sr.RequestError as e:
            return f"Could not request results; {e}"
        except Exception as e:
            return f"Error during transcription: {e}"

class ScribeAgent:
    """Analyzes the text for urgency and category."""
    def analyze(self, text: str) -> Dict[str, str]:
        urgency = "Normal"
        category = "General"
        
        text_lower = text.lower()
        
        if "urgent" in text_lower or "asap" in text_lower or "immediately" in text_lower:
            urgency = "High"
        
        if "schedule" in text_lower or "calendar" in text_lower or "meeting" in text_lower:
            category = "Scheduling"
            
        return {"urgency": urgency, "category": category}

class DatabaseAgent:
    """Manages reading/writing to a local call_logs.json file."""
    def __init__(self, db_path: str = LOG_FILE):
        self.db_path = db_path
        self._ensure_db_exists()

    def _ensure_db_exists(self):
        if not os.path.exists(self.db_path):
            with open(self.db_path, 'w') as f:
                json.dump([], f)

    def log_call(self, log_entry: Dict[str, Any]):
        logs = self.get_logs()
        logs.append(log_entry)
        with open(self.db_path, 'w') as f:
            json.dump(logs, f, indent=4)

    def get_logs(self) -> list:
        if not os.path.exists(self.db_path):
            return []
        try:
            with open(self.db_path, 'r') as f:
                return json.load(f)
        except json.JSONDecodeError:
            return []

class ResponseAgent:
    """Returns a polite string response and generates audio."""
    def generate_response(self, category: str, urgency: str) -> str:
        if urgency == "High":
            return f"I understand this is urgent. I've marked this as High Priority for {category}."
        elif category == "Scheduling":
            return "I've noted your request to schedule a meeting. Our team will check the calendar."
        else:
            return "Thank you for your call. We have logged your message."

    def speak(self, text: str) -> str:
        """Generates audio from text and returns the path to the file."""
        try:
            tts = gTTS(text=text, lang='en')
            # Create a temp file for the response
            with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as fp:
                tts.save(fp.name)
                return fp.name
        except Exception as e:
            print(f"Error generating speech: {e}")
            return None

class Orchestrator:
    """Manages the sub-agents."""
    def __init__(self):
        self.transcriber = TranscriptionAgent()
        self.scribe = ScribeAgent()
        self.db = DatabaseAgent()
        self.responder = ResponseAgent()

    def process_call(self, audio_file_path: str) -> Dict[str, Any]:
        # 1. Transcribe
        text = self.transcriber.transcribe(audio_file_path)
        
        # 2. Analyze
        analysis = self.scribe.analyze(text)
        
        # 3. Respond
        response_text = self.responder.generate_response(analysis["category"], analysis["urgency"])
        response_audio_path = self.responder.speak(response_text)

        # 4. Log
        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "input_text": text,
            "category": analysis["category"],
            "urgency": analysis["urgency"],
            "input_audio_path": audio_file_path, # In a real app, we'd move this from temp to permanent storage
            "response_text": response_text,
            "response_audio_path": response_audio_path
        }
        self.db.log_call(log_entry)
        
        return log_entry

# --- Streamlit UI ---

def main():
    st.set_page_config(page_title="Reception Agent", layout="wide")
    st.title("🤖 Reception Agent Orchestrator (Voice Enabled)")

    # Initialize Orchestrator
    if 'orchestrator' not in st.session_state:
        st.session_state.orchestrator = Orchestrator()

    col1, col2 = st.columns(2)

    with col1:
        st.header("📞 User Interface")
        st.write("Record your voice message:")
        
        # New Audio Input
        audio_value = st.audio_input("Record")

        if audio_value:
            # Save to temp file
            with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp_audio:
                tmp_audio.write(audio_value.read())
                tmp_audio_path = tmp_audio.name
            
            st.info("Processing audio...")
            
            with st.spinner("Transcribing and Analyzing..."):
                result = st.session_state.orchestrator.process_call(tmp_audio_path)
            
            st.success("Call Processed!")
            st.markdown(f"**Transcribed Text:** {result['input_text']}")
            st.markdown(f"**Agent Response:** {result['response_text']}")
            
            if result['response_audio_path']:
                st.audio(result['response_audio_path'])

    with col2:
        st.header("📊 Admin Dashboard")
        st.write("Real-time Call Logs")
        
        if st.button("Refresh Logs"):
            st.rerun()

        db_agent = DatabaseAgent()
        logs = db_agent.get_logs()
        
        if logs:
            for log in reversed(logs):
                urgency_color = "red" if log["urgency"] == "High" else "green"
                with st.container(border=True):
                    st.markdown(f"**Time:** {log['timestamp']}")
                    st.markdown(f"**Message:** {log['input_text']}")
                    st.markdown(f"**Category:** {log['category']}")
                    st.markdown(f"**Urgency:** :{urgency_color}[{log['urgency']}]")
                    if "input_audio_path" in log and os.path.exists(log["input_audio_path"]):
                         st.audio(log["input_audio_path"], format='audio/wav')
        else:
            st.info("No calls logged yet.")

if __name__ == "__main__":
    main()
