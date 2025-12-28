"""
Content Sharpening Service - FastAPI server for AI-powered video enhancement.

This service accepts video uploads and applies AI enhancements to make them
more appealing while maintaining realism.
"""
from fastapi import FastAPI, UploadFile, File, HTTPException, Form, BackgroundTasks
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel
from contextlib import asynccontextmanager
from pathlib import Path
import uuid
import os
import time
import asyncio
from typing import Optional, Dict
from shared.utils import load_env
import sys
from pathlib import Path

# Add current directory to path for local imports
current_dir = Path(__file__).parent
sys.path.insert(0, str(current_dir))

from video_enhancer import VideoEnhancer

# Load environment variables
load_env()

# Configuration
TMP_DIR = Path("tmp")
TMP_DIR.mkdir(exist_ok=True)

# Create tmp directory for this service
SERVICE_TMP_DIR = current_dir / "tmp"
SERVICE_TMP_DIR.mkdir(exist_ok=True)

# Job status storage (in production, use Redis or database)
job_status: Dict[str, Dict] = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for FastAPI app."""
    # Startup: Initialize any required resources
    yield
    
    # Shutdown: Cleanup if needed
    pass

app = FastAPI(
    title="Content Sharpening API",
    description="Service for AI-powered video enhancement",
    version="1.0.0",
    lifespan=lifespan
)

class EnhanceResponse(BaseModel):
    """Response model for enhance endpoint"""
    job_id: str
    status: str
    message: str

class StatusResponse(BaseModel):
    """Response model for status endpoint"""
    job_id: str
    status: str
    progress: Optional[float] = None
    message: Optional[str] = None
    output_path: Optional[str] = None

@app.get("/")
async def home():
    """Home endpoint"""
    return {
        "message": "Content Sharpening Service",
        "status": "running",
        "version": "1.0.0"
    }

@app.get("/health")
async def health():
    """Health check endpoint"""
    return {"status": "healthy"}

async def process_enhancement(
    job_id: str,
    input_path: str,
    output_path: str,
    enhancement_config: Dict
):
    """Background task to process video enhancement."""
    try:
        # Update status to processing
        job_status[job_id] = {
            "status": "processing",
            "progress": 0.0,
            "message": "Starting enhancement...",
            "output_path": None
        }
        
        # Initialize enhancer
        enhancer = VideoEnhancer(
            enable_super_resolution=enhancement_config.get("enable_super_resolution", True),
            enable_color_grading=enhancement_config.get("enable_color_grading", True),
            enable_stabilization=enhancement_config.get("enable_stabilization", True),
            enable_denoising=enhancement_config.get("enable_denoising", True),
            enhancement_level=enhancement_config.get("enhancement_level", "medium"),
            target_resolution=enhancement_config.get("target_resolution"),
            use_openai_guidance=enhancement_config.get("use_openai_guidance", False),
            openai_api_key=os.getenv("OPENAI_API_KEY")
        )
        
        # Update progress
        job_status[job_id]["progress"] = 0.1
        job_status[job_id]["message"] = "Enhancing video..."
        
        # Enhance video
        result_path = enhancer.enhance_video(input_path, output_path)
        
        # Update status to completed
        job_status[job_id] = {
            "status": "completed",
            "progress": 1.0,
            "message": "Enhancement completed successfully",
            "output_path": result_path
        }
        
    except Exception as e:
        # Update status to failed
        job_status[job_id] = {
            "status": "failed",
            "progress": None,
            "message": f"Enhancement failed: {str(e)}",
            "output_path": None
        }

@app.post("/enhance", response_model=EnhanceResponse)
async def enhance_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(..., description="Video file to enhance"),
    enhancement_level: str = Form("medium", description="Enhancement level: light, medium, or aggressive"),
    enable_super_resolution: bool = Form(True, description="Enable super-resolution upscaling"),
    enable_color_grading: bool = Form(True, description="Enable color grading"),
    enable_stabilization: bool = Form(True, description="Enable video stabilization"),
    enable_denoising: bool = Form(True, description="Enable denoising"),
    target_resolution: Optional[str] = Form(None, description="Target resolution (e.g., 1080p, 4k)"),
    use_openai_guidance: bool = Form(False, description="Use OpenAI API for content-aware enhancement guidance")
):
    """
    Upload a video file for enhancement.
    
    The file will be:
    1. Saved to tmp folder with UUID name
    2. Processed with AI enhancements (async)
    3. Enhanced video available via /download/{job_id}
    """
    # Validate enhancement level
    if enhancement_level not in ["light", "medium", "aggressive"]:
        raise HTTPException(
            status_code=400,
            detail="enhancement_level must be 'light', 'medium', or 'aggressive'"
        )
    
    # Validate file type
    if not file.content_type or "video" not in file.content_type:
        # Check extension as fallback
        file_ext = Path(file.filename).suffix.lower() if file.filename else ""
        if file_ext not in [".mp4", ".avi", ".mov", ".mkv", ".webm", ".flv"]:
            raise HTTPException(
                status_code=400,
                detail="File must be a video (mp4, avi, mov, mkv, webm, flv)"
            )
    
    # Generate job ID
    job_id = str(uuid.uuid4())
    
    # Save uploaded file
    file_ext = Path(file.filename).suffix.lower() if file.filename else ".mp4"
    input_path = SERVICE_TMP_DIR / f"{job_id}_input{file_ext}"
    output_path = SERVICE_TMP_DIR / f"{job_id}_output.mp4"
    
    try:
        # Save uploaded file
        with open(input_path, "wb") as f:
            content = await file.read()
            f.write(content)
        
        # Store initial job status
        job_status[job_id] = {
            "status": "queued",
            "progress": 0.0,
            "message": "Video uploaded, queued for processing",
            "output_path": None
        }
        
        # Prepare enhancement configuration
        enhancement_config = {
            "enable_super_resolution": enable_super_resolution,
            "enable_color_grading": enable_color_grading,
            "enable_stabilization": enable_stabilization,
            "enable_denoising": enable_denoising,
            "enhancement_level": enhancement_level,
            "target_resolution": target_resolution,
            "use_openai_guidance": use_openai_guidance
        }
        
        # Start background task
        background_tasks.add_task(
            process_enhancement,
            job_id,
            str(input_path),
            str(output_path),
            enhancement_config
        )
        
        return EnhanceResponse(
            job_id=job_id,
            status="queued",
            message="Video uploaded successfully. Processing started."
        )
    
    except Exception as e:
        # Clean up file on error
        if input_path.exists():
            input_path.unlink()
        raise HTTPException(status_code=500, detail=f"Error processing upload: {str(e)}")

@app.get("/status/{job_id}", response_model=StatusResponse)
async def get_status(job_id: str):
    """Get the status of an enhancement job."""
    if job_id not in job_status:
        raise HTTPException(status_code=404, detail="Job not found")
    
    status_info = job_status[job_id]
    return StatusResponse(
        job_id=job_id,
        status=status_info["status"],
        progress=status_info.get("progress"),
        message=status_info.get("message"),
        output_path=status_info.get("output_path")
    )

@app.get("/download/{job_id}")
async def download_video(job_id: str):
    """Download the enhanced video."""
    if job_id not in job_status:
        raise HTTPException(status_code=404, detail="Job not found")
    
    status_info = job_status[job_id]
    
    if status_info["status"] != "completed":
        raise HTTPException(
            status_code=400,
            detail=f"Job is not completed. Current status: {status_info['status']}"
        )
    
    output_path = status_info.get("output_path")
    if not output_path or not os.path.exists(output_path):
        raise HTTPException(status_code=404, detail="Enhanced video file not found")
    
    return FileResponse(
        output_path,
        media_type="video/mp4",
        filename=f"enhanced_{job_id}.mp4"
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5002, reload=True)

