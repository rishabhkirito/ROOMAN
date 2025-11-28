import asyncio
import edge_tts
import tempfile
import os
import time

async def test_edge_tts():
    print("Testing EdgeTTS...")
    text = "This is a test of the Microsoft Edge Text to Speech service. It should be much faster than Google TTS."
    voice = "en-US-AriaNeural"
    
    start_time = time.time()
    communicate = edge_tts.Communicate(text, voice)
    
    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as fp:
        output_path = fp.name
        
    await communicate.save(output_path)
    end_time = time.time()
    
    print(f"Time taken: {end_time - start_time:.4f} seconds")
    print(f"Audio saved to: {output_path}")
    
    # Verify file exists and has size
    if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
        print("SUCCESS: Audio file created.")
    else:
        print("ERROR: Audio file creation failed.")
        
    # Clean up
    # os.remove(output_path)

if __name__ == "__main__":
    asyncio.run(test_edge_tts())
