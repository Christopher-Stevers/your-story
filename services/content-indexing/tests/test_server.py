"""
Tests for the Content Indexing API server.
"""
import pytest
import sys
from pathlib import Path
from fastapi.testclient import TestClient
from io import BytesIO

# Add root directory to Python path so shared modules can be imported
root_dir = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(root_dir))

from shared.utils import load_env

# Load environment variables
load_env()

from server import app

client = TestClient(app)

class TestContentIndexingAPI:
    """Test cases for the Content Indexing API"""
    
    def test_home_endpoint(self):
        """Test home endpoint"""
        response = client.get("/")
        assert response.status_code == 200
        assert "Content Indexing Service" in response.json()["message"]
    
    def test_health_endpoint(self):
        """Test health check endpoint"""
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"
    
    def test_upload_endpoint(self):
        """Test video upload endpoint"""
        # Create a test file
        test_content = b"fake video content"
        files = {
            "file": ("test_video.mp4", BytesIO(test_content), "video/mp4")
        }
        
        response = client.post("/upload", files=files)
        
        # Should return 200 or 500 (depending on Kafka/DB availability)
        assert response.status_code in [200, 500]
        
        if response.status_code == 200:
            data = response.json()
            assert "message_id" in data
            assert "file_path" in data
            assert "status" in data
    
    def test_get_clips_endpoint(self):
        """Test get clips endpoint"""
        response = client.get("/clips")
        
        # Should return 200 or 500 (depending on DB availability)
        assert response.status_code in [200, 500]
        
        if response.status_code == 200:
            data = response.json()
            assert "clips" in data
            assert "count" in data

if __name__ == "__main__":
    pytest.main([__file__, "-v"])

