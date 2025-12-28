"""
Tests for the FastAPI server endpoints.
Run with: pytest test_server.py -v
"""
import pytest
import sys
from pathlib import Path
from fastapi.testclient import TestClient
from io import BytesIO

# Add root directory to Python path so shared modules can be imported
root_dir = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(root_dir))

from server import app

# Create test client
client = TestClient(app)


class TestHandleChatRequest:
    """Test cases for the /handle-chat-request endpoint"""

    def test_handle_chat_request_success(self):
        """Test successful chat request with two files and a string"""
        # Create test files
        file1_content = b"Test content for file 1"
        file2_content = b"Test content for file 2"
        
        files = {
            "file1": ("test1.txt", BytesIO(file1_content), "text/plain"),
            "file2": ("test2.txt", BytesIO(file2_content), "text/plain")
        }
        
        data = {
            "some_string": "test message"
        }
        
        response = client.post("/handle-chat-request", files=files, data=data)
        
        assert response.status_code == 200
        result = response.json()
        
        assert result["filename_1"] == "test1.txt"
        assert result["filename_2"] == "test2.txt"
        assert result["content_type_1"] == "text/plain"
        assert result["content_type_2"] == "text/plain"
        assert result["received_string"] == "test message"

    
    def test_handle_chat_request_missing_file2(self):
        """Test that missing file2 returns 422 validation error"""
        file1_content = b"Test content for file 1"
        
        files = {
            "file1": ("test1.txt", BytesIO(file1_content), "text/plain")
        }
        
        data = {
            "some_string": "test message"
        }
        
        response = client.post("/handle-chat-request", files=files, data=data)
        
        assert response.status_code == 422  # Unprocessable Entity

    def test_handle_chat_request_missing_string(self):
        """Test that missing some_string returns 422 validation error"""
        file1_content = b"Test content for file 1"
        file2_content = b"Test content for file 2"
        
        files = {
            "file1": ("test1.txt", BytesIO(file1_content), "text/plain"),
            "file2": ("test2.txt", BytesIO(file2_content), "text/plain")
        }
        
        data = {}
        
        response = client.post("/handle-chat-request", files=files, data=data)
        
        assert response.status_code == 422  # Unprocessable Entity

    def test_handle_chat_request_empty_string(self):
        """Test with empty string (FastAPI Form validation requires non-empty)"""
        file1_content = b"Test content for file 1"
        file2_content = b"Test content for file 2"
        
        files = {
            "file1": ("test1.txt", BytesIO(file1_content), "text/plain"),
            "file2": ("test2.txt", BytesIO(file2_content), "text/plain")
        }
        
        data = {
            "some_string": ""
        }
        
        response = client.post("/handle-chat-request", files=files, data=data)
        
        # FastAPI Form(...) validation requires a non-empty value
        assert response.status_code == 422  # Unprocessable Entity

    def test_handle_chat_request_large_string(self):
        """Test with a large string parameter"""
        file1_content = b"Test content for file 1"
        file2_content = b"Test content for file 2"
        
        files = {
            "file1": ("test1.txt", BytesIO(file1_content), "text/plain"),
            "file2": ("test2.txt", BytesIO(file2_content), "text/plain")
        }
        
        large_string = "a" * 1000
        data = {
            "some_string": large_string
        }
        
        response = client.post("/handle-chat-request", files=files, data=data)
        
        assert response.status_code == 200
        result = response.json()
        assert result["received_string"] == large_string
        assert len(result["received_string"]) == 1000

    def test_handle_chat_request_special_characters_in_string(self):
        """Test with special characters in the string parameter"""
        file1_content = b"Test content for file 1"
        file2_content = b"Test content for file 2"
        
        files = {
            "file1": ("test1.txt", BytesIO(file1_content), "text/plain"),
            "file2": ("test2.txt", BytesIO(file2_content), "text/plain")
        }
        
        special_string = "Hello! @#$%^&*() 测试 🚀"
        data = {
            "some_string": special_string
        }
        
        response = client.post("/handle-chat-request", files=files, data=data)
        
        assert response.status_code == 200
        result = response.json()
        assert result["received_string"] == special_string


class TestOtherEndpoints:
    """Test cases for other endpoints"""

    def test_home_endpoint(self):
        """Test the home endpoint"""
        response = client.get("/")
        
        assert response.status_code == 200
        result = response.json()
        assert "message" in result
        assert "status" in result
        assert result["status"] == "Server is running"

    def test_health_endpoint(self):
        """Test the health check endpoint"""
        response = client.get("/health")
        
        assert response.status_code == 200
        result = response.json()
        assert result["status"] == "healthy"

    def test_openapi_json_endpoint(self):
        """Test the OpenAPI JSON endpoint"""
        response = client.get("/openapi.json")
        
        assert response.status_code == 200
        result = response.json()
        assert "openapi" in result
        assert "info" in result
        assert result["info"]["title"] == "Video Editing API"

    def test_docs_endpoint(self):
        """Test that Swagger UI is accessible at /docs"""
        response = client.get("/docs")
        
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

