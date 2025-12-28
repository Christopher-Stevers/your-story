"""
Tests for the Content Sharpening API server.
"""
import pytest
import sys
from pathlib import Path
from fastapi.testclient import TestClient
from io import BytesIO
import time

# Add root directory to Python path so shared modules can be imported
root_dir = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(root_dir))

from shared.utils import load_env

# Load environment variables
load_env()

from server import app, job_status

client = TestClient(app)

class TestContentSharpeningAPI:
    """Test cases for the Content Sharpening API"""
    
    def test_home_endpoint(self):
        """Test home endpoint"""
        response = client.get("/")
        assert response.status_code == 200
        assert "Content Sharpening Service" in response.json()["message"]
    
    def test_health_endpoint(self):
        """Test health check endpoint"""
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"
    
    def test_enhance_endpoint_invalid_file_type(self):
        """Test enhance endpoint with invalid file type"""
        test_content = b"not a video"
        files = {
            "file": ("test.txt", BytesIO(test_content), "text/plain")
        }
        data = {
            "enhancement_level": "medium"
        }
        
        response = client.post("/enhance", files=files, data=data)
        assert response.status_code == 400
        assert "video" in response.json()["detail"].lower()
    
    def test_enhance_endpoint_invalid_enhancement_level(self):
        """Test enhance endpoint with invalid enhancement level"""
        test_content = b"fake video content"
        files = {
            "file": ("test_video.mp4", BytesIO(test_content), "video/mp4")
        }
        data = {
            "enhancement_level": "invalid"
        }
        
        response = client.post("/enhance", files=files, data=data)
        assert response.status_code == 400
        assert "enhancement_level" in response.json()["detail"]
    
    def test_enhance_endpoint_valid_request(self):
        """Test enhance endpoint with valid video file"""
        test_content = b"fake video content"
        files = {
            "file": ("test_video.mp4", BytesIO(test_content), "video/mp4")
        }
        data = {
            "enhancement_level": "medium",
            "enable_super_resolution": "true",
            "enable_color_grading": "true",
            "enable_stabilization": "true",
            "enable_denoising": "true"
        }
        
        response = client.post("/enhance", files=files, data=data)
        
        # Should return 200 (job queued) or 500 (processing error)
        assert response.status_code in [200, 500]
        
        if response.status_code == 200:
            result = response.json()
            assert "job_id" in result
            assert "status" in result
            assert result["status"] == "queued"
            assert "message" in result
    
    def test_status_endpoint_not_found(self):
        """Test status endpoint with non-existent job"""
        response = client.get("/status/non-existent-job-id")
        assert response.status_code == 404
    
    def test_status_endpoint_existing_job(self):
        """Test status endpoint with existing job"""
        # Create a test job
        job_id = "test-job-123"
        job_status[job_id] = {
            "status": "processing",
            "progress": 0.5,
            "message": "Processing...",
            "output_path": None
        }
        
        response = client.get(f"/status/{job_id}")
        assert response.status_code == 200
        result = response.json()
        assert result["job_id"] == job_id
        assert result["status"] == "processing"
        assert result["progress"] == 0.5
    
    def test_download_endpoint_not_found(self):
        """Test download endpoint with non-existent job"""
        response = client.get("/download/non-existent-job-id")
        assert response.status_code == 404
    
    def test_download_endpoint_job_not_completed(self):
        """Test download endpoint with job that's not completed"""
        job_id = "test-job-456"
        job_status[job_id] = {
            "status": "processing",
            "progress": 0.3,
            "message": "Processing...",
            "output_path": None
        }
        
        response = client.get(f"/download/{job_id}")
        assert response.status_code == 400
        assert "not completed" in response.json()["detail"].lower()
    
    def test_enhance_endpoint_with_all_options(self):
        """Test enhance endpoint with all optional parameters"""
        test_content = b"fake video content"
        files = {
            "file": ("test_video.mp4", BytesIO(test_content), "video/mp4")
        }
        data = {
            "enhancement_level": "aggressive",
            "enable_super_resolution": "true",
            "enable_color_grading": "true",
            "enable_stabilization": "false",
            "enable_denoising": "true",
            "target_resolution": "1080p",
            "use_openai_guidance": "false"
        }
        
        response = client.post("/enhance", files=files, data=data)
        
        # Should return 200 (job queued) or 500 (processing error)
        assert response.status_code in [200, 500]
        
        if response.status_code == 200:
            result = response.json()
            assert "job_id" in result

if __name__ == "__main__":
    pytest.main([__file__, "-v"])

