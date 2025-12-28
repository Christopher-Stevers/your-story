"""
Execute Create Clip Service - FastAPI server.

Orchestrates content planning and video editing services to create videos
based on user prompts and send them via email.
"""
from fastapi import FastAPI, HTTPException, BackgroundTasks, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr
from typing import Optional
import uuid
import asyncio
from shared.utils import load_env
from orchestrator import create_clip_job

# Load environment variables
load_env()

app = FastAPI(
    title="Execute Create Clip API",
    description="Service for orchestrating video creation from prompts",
    version="1.0.0"
)

# Mount static files
try:
    from pathlib import Path
    static_path = Path(__file__).parent / "static"
    if static_path.exists():
        app.mount("/static", StaticFiles(directory=str(static_path)), name="static")
except Exception as e:
    print(f"Warning: Could not mount static files: {e}")

# In-memory job tracking (in production, use a database)
jobs = {}


# Request/Response Models
class CreateClipRequest(BaseModel):
    """Request model for creating a video clip"""
    business_name: str
    business_description: str
    business_type: Optional[str] = None
    target_audience: Optional[str] = None
    video_aims: str  # User's prompt for the video plan
    email: EmailStr


class CreateClipResponse(BaseModel):
    """Response model for create clip request"""
    job_id: str
    status: str
    message: str


class JobStatusResponse(BaseModel):
    """Response model for job status"""
    job_id: str
    status: str
    message: Optional[str] = None
    email: Optional[str] = None


@app.get("/")
async def home(request: Request):
    """Serve the web frontend"""
    try:
        from pathlib import Path
        static_path = Path(__file__).parent / "static" / "index.html"
        if static_path.exists():
            return FileResponse(str(static_path))
        else:
            return JSONResponse({
                "message": "Execute Create Clip Service",
                "status": "running",
                "version": "1.0.0",
                "note": "Frontend not found. Please ensure static/index.html exists."
            })
    except Exception as e:
        return JSONResponse({
            "message": "Execute Create Clip Service",
            "status": "running",
            "version": "1.0.0",
            "error": str(e)
        })


@app.get("/health")
async def health():
    """Health check endpoint"""
    return {"status": "healthy"}


async def process_clip_job(job_id: str, request_data: CreateClipRequest):
    """Background task to process the clip creation job"""
    try:
        jobs[job_id]["status"] = "planning"
        jobs[job_id]["message"] = "Generating video plan..."
        
        result = await create_clip_job(
            business_name=request_data.business_name,
            business_description=request_data.business_description,
            business_type=request_data.business_type,
            target_audience=request_data.target_audience,
            video_aims=request_data.video_aims,
            email=request_data.email
        )
        
        jobs[job_id]["status"] = result["status"]
        jobs[job_id]["message"] = result.get("message", "Completed")
        jobs[job_id]["email"] = result.get("email")
        
    except Exception as e:
        jobs[job_id]["status"] = "failed"
        jobs[job_id]["message"] = f"Error: {str(e)}"
        print(f"Job {job_id} failed: {e}")


@app.post("/api/create-clip", response_model=CreateClipResponse)
async def create_clip(
    request: CreateClipRequest,
    background_tasks: BackgroundTasks
):
    """
    Create a video clip based on the provided prompt.
    
    This endpoint:
    1. Creates a business in content-planning service
    2. Generates a video plan
    3. Executes the plan via video-editing service
    4. Sends the video via email
    
    Returns immediately with a job_id for tracking.
    """
    job_id = str(uuid.uuid4())
    
    # Initialize job status
    jobs[job_id] = {
        "job_id": job_id,
        "status": "pending",
        "message": "Job created, starting processing...",
        "email": request.email,
        "created_at": asyncio.get_event_loop().time()
    }
    
    # Start background task
    background_tasks.add_task(process_clip_job, job_id, request)
    
    return CreateClipResponse(
        job_id=job_id,
        status="pending",
        message="Job created successfully. Use /api/status/{job_id} to check progress."
    )


@app.get("/api/status/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str):
    """Get the status of a clip creation job"""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs[job_id]
    return JobStatusResponse(
        job_id=job["job_id"],
        status=job["status"],
        message=job.get("message"),
        email=job.get("email")
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5004, reload=True)

