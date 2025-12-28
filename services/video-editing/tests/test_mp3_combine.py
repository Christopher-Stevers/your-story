"""
Test for handle_chat_request endpoint with MP3 files.
Tests combining test1.mp3 and test2.mp3
"""
import pytest
import sys
from pathlib import Path
from fastapi.testclient import TestClient

# Add root directory to Python path so shared modules can be imported
root_dir = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(root_dir))
sys.path.insert(0, str(Path(__file__).parent.parent))

from server import app
import os
from shared.utils import get_root_dir, load_env

# Load environment variables from root .env file
load_env()

def test_handle_chat_request_with_mp3_files():
    """Test handle_chat_request endpoint with test1.mp3 and test2.mp3 files"""
    # Ensure .env is loaded
    load_env(override=True)
    
    # Check for OpenAI API key
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        pytest.skip("OPENAI_API_KEY environment variable not set. Set it in .env file to run this test.")
    
    # Check if MP3 files exist in root directory
    root_dir = get_root_dir()
    test1_path = root_dir / "test1.mp3"
    test2_path = root_dir / "test2.mp3"
    
    if not test1_path.exists():
        pytest.skip(f"test1.mp3 not found at {test1_path}")
    if not test2_path.exists():
        pytest.skip(f"test2.mp3 not found at {test2_path}")
    
    # Use TestClient as context manager to ensure lifespan events run
    with TestClient(app) as client:
        # Open the MP3 files
        with open(str(test1_path), "rb") as f1, open(str(test2_path), "rb") as f2:
            files = {
                "file1": ("test1.mp3", f1, "audio/mpeg"),
                "file2": ("test2.mp3", f2, "audio/mpeg")
            }
            
            data = {
                "some_string": "Please combine test1.mp3 and test2.mp3 into a single audio file called output.mp3"
            }
            
            response = client.post(
                "/handle-chat-request",
                files=files,
                data=data,
            )
            
            # Only print errors
            if response.status_code != 200:
                print(f"Error: Status {response.status_code}, Response: {response.text}")
            else:
                result = response.json()
                if 'error' in result:
                    print(f"Error: {result.get('error')}")
            
            # Assertions
            assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
            
            result = response.json()
            assert "filename_1" in result
            assert "filename_2" in result
            assert result["filename_1"] == "test1.mp3"
            assert result["filename_2"] == "test2.mp3"
            assert "received_string" in result
            assert result["received_string"] == data["some_string"]
            
            # Check if we got a response (either final_response or error)
            assert "final_response" in result or "error" in result, "Response should contain either final_response or error"

if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])

