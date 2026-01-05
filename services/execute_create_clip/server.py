"""
Execute Create Clip Service - FastAPI server.

Orchestrates content planning and video editing services to create videos
based on user prompts and send them via email.
"""
from fastapi import FastAPI, HTTPException, BackgroundTasks, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr, Field
from typing import Optional
import uuid
import asyncio
from shared.utils import load_env

# Load environment variables
load_env()

# Import orchestrator functions with error handling
try:
    from orchestrator import create_clip_job, create_clip_from_plan
    print("[Server] Successfully imported orchestrator functions", flush=True)
except ImportError as e:
    print(f"[Server] ERROR: Failed to import orchestrator functions: {e}", flush=True)
    import traceback
    traceback.print_exc()
    raise
except Exception as e:
    print(f"[Server] ERROR: Unexpected error importing orchestrator: {e}", flush=True)
    import traceback
    traceback.print_exc()
    raise

app = FastAPI(
    title="Execute Create Clip API",
    description="""
    Service for orchestrating end-to-end video creation from prompts or existing plans.
    
    **Key Features:**
    - Creates business records in content-planning service
    - Generates AI-powered video plans
    - Creates videos from existing plans
    - Executes video creation via video-editing service
    - Sends completed videos via email
    - Background job processing with status tracking
    
    **Endpoints:**
    - `POST /api/create-clip` - Create video from business info (generates new plan)
    - `POST /api/create-clip-from-plan` - Create video from existing plan ID
    - `GET /api/status/{job_id}` - Check job status
    
    **Workflow:**
    1. Submit a create-clip request (with business info OR existing plan_id)
    2. Receive a job_id for tracking
    3. Check job status to monitor progress
    4. Receive video via email when complete
    """,
    version="1.0.0",
    docs_url="/docs",  # Swagger UI at /docs
    redoc_url="/redoc",  # ReDoc at /redoc
    openapi_url="/openapi.json"  # OpenAPI JSON endpoint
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
    """
    Request model for creating a video clip.
    
    This orchestrates the entire video creation process:
    - Creates a business record
    - Generates a video plan using AI
    - Executes the plan to create the video
    - Sends the video via email
    """
    business_name: str = Field(..., description="Name of your business", example="Joe's Coffee Shop")
    business_description: str = Field(..., description="Detailed description of your business", example="A cozy neighborhood coffee shop specializing in artisanal coffee")
    business_type: Optional[str] = Field(None, description="Type of business (e.g., 'Retail', 'Service')", example="Retail/Food Service")
    target_audience: Optional[str] = Field(None, description="Description of your target customers", example="Local residents, coffee enthusiasts")
    video_aims: str = Field(..., description="What you want to achieve with this video (e.g., 'Create engaging social media content to attract new customers')", example="Create engaging social media content to attract new customers")
    email: EmailStr = Field(..., description="Email address where the completed video will be sent", example="user@example.com")


class CreateClipFromPlanRequest(BaseModel):
    """
    Request model for creating a video clip from an existing plan.
    
    This uses an existing plan from the content-planning service:
    - Fetches the existing plan by ID
    - Executes the plan to create the video
    - Sends the video via email
    """
    plan_id: str = Field(
        ...,
        description="UUID of an existing plan from the content-planning service. Get plan IDs from GET http://localhost:5003/plans",
        example="123e4567-e89b-12d3-a456-426614174000"
    )
    email: EmailStr = Field(
        ...,
        description="Email address where the completed video will be sent",
        example="user@example.com"
    )


class CreateClipResponse(BaseModel):
    """
    Response model for create clip request.
    
    Returns immediately with a job_id that can be used to track progress.
    The actual video creation happens in the background.
    """
    job_id: str
    status: str
    message: str


class JobStatusResponse(BaseModel):
    """
    Response model for job status.
    
    Use this to check the progress of a video creation job.
    Status can be: 'pending', 'planning', 'executing', 'completed', or 'failed'
    """
    job_id: str
    status: str
    message: Optional[str] = None
    email: Optional[str] = None


@app.get(
    "/",
    tags=["default"],
    summary="Home endpoint",
    description="Returns service information and serves the web frontend if available"
)
async def home(request: Request):
    """Serve the web frontend or return service information"""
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


@app.get(
    "/health",
    tags=["default"],
    summary="Health check endpoint",
    description="Returns the health status of the server"
)
async def health():
    """Health check endpoint"""
    # Verify orchestrator functions are callable
    try:
        if not callable(create_clip_job):
            return {"status": "unhealthy", "error": "create_clip_job is not callable"}
        if not callable(create_clip_from_plan):
            return {"status": "unhealthy", "error": "create_clip_from_plan is not callable"}
        return {"status": "healthy", "orchestrator_functions": "available"}
    except Exception as e:
        return {"status": "unhealthy", "error": str(e)}


async def process_clip_job(job_id: str, request_data: CreateClipRequest):
    """Background task to process the clip creation job"""
    import traceback
    import sys
    import json
    import time
    
    # #region agent log
    try:
        with open(r'd:\Chris\Startups\your-story\.cursor\debug.log', 'a') as f:
            f.write(json.dumps({
                "sessionId": "debug-session",
                "runId": "run1",
                "hypothesisId": "C",
                "location": "server.py:190",
                "message": "Background task started",
                "data": {"job_id": job_id, "function": "process_clip_job"},
                "timestamp": int(time.time() * 1000)
            }) + "\n")
    except: pass
    # #endregion
    
    try:
        print(f"[Job {job_id}] Starting clip creation job", flush=True)
        sys.stdout.flush()
        
        # #region agent log
        try:
            with open(r'd:\Chris\Startups\your-story\.cursor\debug.log', 'a') as f:
                f.write(json.dumps({
                    "sessionId": "debug-session",
                    "runId": "run1",
                    "hypothesisId": "C",
                    "location": "server.py:199",
                    "message": "Setting status to planning",
                    "data": {"job_id": job_id},
                    "timestamp": int(time.time() * 1000)
                }) + "\n")
        except: pass
        # #endregion
        
        jobs[job_id]["status"] = "planning"
        jobs[job_id]["message"] = "Generating video plan..."
        
        print(f"[Job {job_id}] Calling create_clip_job...", flush=True)
        
        # #region agent log
        try:
            with open(r'd:\Chris\Startups\your-story\.cursor\debug.log', 'a') as f:
                f.write(json.dumps({
                    "sessionId": "debug-session",
                    "runId": "run1",
                    "hypothesisId": "D",
                    "location": "server.py:202",
                    "message": "Before calling create_clip_job",
                    "data": {"job_id": job_id, "business_name": request_data.business_name[:50]},
                    "timestamp": int(time.time() * 1000)
                }) + "\n")
        except: pass
        # #endregion
        
        result = await create_clip_job(
            business_name=request_data.business_name,
            business_description=request_data.business_description,
            business_type=request_data.business_type,
            target_audience=request_data.target_audience,
            video_aims=request_data.video_aims,
            email=request_data.email
        )
        
        # #region agent log
        try:
            with open(r'd:\Chris\Startups\your-story\.cursor\debug.log', 'a') as f:
                f.write(json.dumps({
                    "sessionId": "debug-session",
                    "runId": "run1",
                    "hypothesisId": "D",
                    "location": "server.py:220",
                    "message": "After create_clip_job returned",
                    "data": {"job_id": job_id, "result_status": result.get("status")},
                    "timestamp": int(time.time() * 1000)
                }) + "\n")
        except: pass
        # #endregion
        
        print(f"[Job {job_id}] create_clip_job completed: {result}", flush=True)
        
        jobs[job_id]["status"] = result["status"]
        jobs[job_id]["message"] = result.get("message", "Completed")
        jobs[job_id]["email"] = result.get("email")
        
        print(f"[Job {job_id}] Job completed successfully", flush=True)
        
    except Exception as e:
        # #region agent log
        try:
            with open(r'd:\Chris\Startups\your-story\.cursor\debug.log', 'a') as f:
                f.write(json.dumps({
                    "sessionId": "debug-session",
                    "runId": "run1",
                    "hypothesisId": "D",
                    "location": "server.py:235",
                    "message": "Exception in process_clip_job",
                    "data": {"job_id": job_id, "error": str(e), "error_type": type(e).__name__},
                    "timestamp": int(time.time() * 1000)
                }) + "\n")
        except: pass
        # #endregion
        
        jobs[job_id]["status"] = "failed"
        jobs[job_id]["message"] = f"Error: {str(e)}"
        print(f"[Job {job_id}] Job failed: {e}", flush=True)
        print(f"[Job {job_id}] Traceback:", flush=True)
        traceback.print_exc()
        sys.stderr.flush()
        sys.stdout.flush()


async def process_clip_from_plan_job(job_id: str, plan_id: str, email: str):
    """Background task to process clip creation from existing plan"""
    import traceback
    import sys
    
    try:
        print(f"[Job {job_id}] Starting clip creation from plan {plan_id}", flush=True)
        sys.stdout.flush()
        
        jobs[job_id]["status"] = "executing"
        jobs[job_id]["message"] = f"Fetching plan {plan_id} and creating video..."
        
        print(f"[Job {job_id}] Calling create_clip_from_plan...", flush=True)
        result = await create_clip_from_plan(
            plan_id=plan_id,
            email=email
        )
        
        print(f"[Job {job_id}] create_clip_from_plan completed: {result}", flush=True)
        
        jobs[job_id]["status"] = result["status"]
        jobs[job_id]["message"] = result.get("message", "Completed")
        jobs[job_id]["email"] = result.get("email")
        
        print(f"[Job {job_id}] Job completed successfully", flush=True)
        
    except Exception as e:
        jobs[job_id]["status"] = "failed"
        jobs[job_id]["message"] = f"Error: {str(e)}"
        print(f"[Job {job_id}] Job failed: {e}", flush=True)
        print(f"[Job {job_id}] Traceback:", flush=True)
        traceback.print_exc()
        sys.stderr.flush()
        sys.stdout.flush()


@app.post(
    "/api/create-clip",
    response_model=CreateClipResponse,
    tags=["clips"],
    summary="Create a video clip",
    description="""
    Create a video clip based on the provided business information and video aims.
    
    This endpoint orchestrates the entire video creation process:
    1. Creates a business record in the content-planning service
    2. Generates an AI-powered video plan based on your video aims
    3. Executes the plan via the video-editing service
    4. Sends the completed video via email
    
    **Important:**
    - Returns immediately with a `job_id` for tracking
    - Video creation happens in the background
    - Use `/api/status/{job_id}` to check progress
    - The video will be sent to the provided email when complete
    
    **Request Body:**
    - `business_name`: Name of your business
    - `business_description`: Detailed description of your business
    - `business_type`: Optional - Type of business (e.g., "Retail", "Service")
    - `target_audience`: Optional - Description of your target customers
    - `video_aims`: **Required** - What you want to achieve with this video (e.g., "Create engaging social media content to attract new customers")
    - `email`: **Required** - Email address to receive the completed video
    """
)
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
    import json
    import time
    
    # #region agent log
    try:
        with open(r'd:\Chris\Startups\your-story\.cursor\debug.log', 'a') as f:
            f.write(json.dumps({
                "sessionId": "debug-session",
                "runId": "run1",
                "hypothesisId": "C",
                "location": "server.py:270",
                "message": "Before adding background task",
                "data": {"job_id": job_id},
                "timestamp": int(time.time() * 1000)
            }) + "\n")
    except: pass
    # #endregion
    
    print(f"[Server] Adding background task for job {job_id}", flush=True)
    background_tasks.add_task(process_clip_job, job_id, request)
    
    # #region agent log
    try:
        with open(r'd:\Chris\Startups\your-story\.cursor\debug.log', 'a') as f:
            f.write(json.dumps({
                "sessionId": "debug-session",
                "runId": "run1",
                "hypothesisId": "C",
                "location": "server.py:275",
                "message": "After adding background task",
                "data": {"job_id": job_id},
                "timestamp": int(time.time() * 1000)
            }) + "\n")
    except: pass
    # #endregion
    
    print(f"[Server] Background task added for job {job_id}", flush=True)
    
    return CreateClipResponse(
        job_id=job_id,
        status="pending",
        message="Job created successfully. Use /api/status/{job_id} to check progress."
    )


@app.post(
    "/api/create-clip-from-plan",
    response_model=CreateClipResponse,
    tags=["clips"],
    summary="Create a video clip from existing plan",
    description="""
    Create a video clip from an existing plan in the content-planning service.
    
    This endpoint:
    1. Fetches the existing plan by ID from content-planning service
    2. Executes the plan via the video-editing service
    3. Sends the completed video via email
    
    **Important:**
    - Returns immediately with a `job_id` for tracking
    - Video creation happens in the background
    - Use `/api/status/{job_id}` to check progress
    - The video will be sent to the provided email when complete
    
    **Request Body:**
    - `plan_id`: **Required** - UUID of an existing plan from content-planning service
    - `email`: **Required** - Email address to receive the completed video
    
    **Note:** The plan must exist in the content-planning service. 
    You can list plans using `GET http://localhost:5003/plans` or get a specific plan with `GET http://localhost:5003/plans/{plan_id}`
    """
)
async def create_clip_from_plan_endpoint(
    request: CreateClipFromPlanRequest,
    background_tasks: BackgroundTasks
):
    """
    Create a video clip from an existing plan.
    
    This endpoint:
    1. Fetches the existing plan from content-planning service
    2. Executes the plan via video-editing service
    3. Sends the video via email
    
    Returns immediately with a job_id for tracking.
    """
    job_id = str(uuid.uuid4())
    
    # Initialize job status
    jobs[job_id] = {
        "job_id": job_id,
        "status": "pending",
        "message": "Job created, fetching plan...",
        "email": request.email,
        "created_at": asyncio.get_event_loop().time()
    }
    
    # Start background task
    print(f"[Server] Adding background task for job {job_id} (plan_id: {request.plan_id})", flush=True)
    background_tasks.add_task(process_clip_from_plan_job, job_id, request.plan_id, request.email)
    print(f"[Server] Background task added for job {job_id}", flush=True)
    
    return CreateClipResponse(
        job_id=job_id,
        status="pending",
        message="Job created successfully. Use /api/status/{job_id} to check progress."
    )


@app.get(
    "/api/status/{job_id}",
    response_model=JobStatusResponse,
    tags=["clips"],
    summary="Get job status",
    description="""
    Get the current status of a video creation job.
    
    **Status Values:**
    - `pending`: Job created, waiting to start
    - `planning`: Generating video plan using AI (only for /api/create-clip)
    - `executing`: Creating the video based on the plan
    - `completed`: Video created and sent via email
    - `failed`: An error occurred during processing
    
    **Response includes:**
    - Current status
    - Progress message
    - Email address where video will be sent (when completed)
    """
)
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

