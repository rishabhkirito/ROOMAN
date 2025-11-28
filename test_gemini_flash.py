import os
import google.generativeai as genai
from dotenv import load_dotenv
from gtts import gTTS
import tempfile
import json

# Load .env
load_dotenv()

def test_gemini_flash_integration():
    print("Testing Gemini Flash Integration...")
    
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("ERROR: GEMINI_API_KEY not found in .env")
        return

    print(f"API Key found: {api_key[:5]}...")
    genai.configure(api_key=api_key)
    
    # List models
    print("Listing available models...")
    try:
        for m in genai.list_models():
            if 'generateContent' in m.supported_generation_methods:
                print(f"- {m.name}")
    except Exception as e:
        print(f"Error listing models: {e}")
        return

    # 1. Create a sample audio file
    print("Generating sample audio...")
    text_to_say = "Hello, I would like to schedule a meeting with the marketing team."
    tts = gTTS(text=text_to_say, lang='en')
    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as fp:
        tts.save(fp.name)
        audio_path = fp.name
    print(f"Sample audio saved to: {audio_path}")
    
    # 2. Call Gemini
    print("Calling Gemini 1.5 Flash...")
    
    try:
        myfile = genai.upload_file(audio_path)
        
        # Try multiple model variants
        model_names = [
            "gemini-1.5-flash", 
            "gemini-1.5-flash-latest", 
            "gemini-1.5-flash-001", 
            "gemini-1.5-flash-002",
            "gemini-2.0-flash-exp", # Just in case
            "gemini-pro"
        ]
        
        model = None
        for name in model_names:
            print(f"Trying model: {name}...")
            try:
                model = genai.GenerativeModel(name)
                # Test generation with a simple text prompt first to verify model existence/access
                # Actually, upload_file is already done, let's just try the real prompt.
                # But if the model doesn't exist, GenerativeModel constructor might not fail, generate_content will.
                result = model.generate_content([myfile, "Describe this audio."])
                print(f"SUCCESS with model: {name}")
                break
            except Exception as e:
                print(f"Failed with {name}: {e}")
                model = None
        
        if not model:
            print("ERROR: Could not find a working model.")
            return

        prompt = """
        Return a STRICT JSON object with exactly two fields: 
        1. 'user_transcript': The exact transcription.
        2. 'ai_response': A polite response.
        """
        
        result = model.generate_content([myfile, prompt])
        print(f"Raw Response: {result.text}")
        
        # 3. Verify JSON structure
        text_response = result.text.strip()
        if text_response.startswith("```json"):
            text_response = text_response[7:-3]
        elif text_response.startswith("```"):
            text_response = text_response[3:-3]
            
        data = json.loads(text_response)
        
        assert "user_transcript" in data
        assert "ai_response" in data
        print("JSON Structure Verified.")
        print(f"Transcript: {data['user_transcript']}")
        print(f"AI Response: {data['ai_response']}")
        
        print("SUCCESS: Gemini Flash Integration Test Passed!")
        
    except Exception as e:
        print(f"ERROR: {e}")
    finally:
        if os.path.exists(audio_path):
            os.remove(audio_path)

if __name__ == "__main__":
    test_gemini_flash_integration()
