"""
Content Indexing Service - FastAPI server for video/audio upload and indexing.

This service accepts video/audio uploads, converts them to standard formats,
and sends indexing jobs to Kafka for processing.
"""
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from contextlib import asynccontextmanager
from pathlib import Path
import uuid
import os
import time
from typing import Optional
from pathlib import Path as PathLib
from dotenv import load_dotenv

from kafka_producer import send_indexing_job
from database import init_db, get_db_connection

# Load .env from root directory
root_dir = PathLib(__file__).parent.parent
load_dotenv(root_dir / '.env')

# Configuration
TMP_DIR = Path("tmp")
TMP_DIR.mkdir(exist_ok=True)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for FastAPI app."""
    # Startup: Initialize database
    init_db()
    
    yield
    
    # Shutdown: Cleanup if needed
    pass

app = FastAPI(
    title="Content Indexing API",
    description="Service for uploading and indexing video/audio content",
    version="1.0.0",
    lifespan=lifespan
)

class UploadResponse(BaseModel):
    """Response model for upload endpoint"""
    message_id: str
    file_path: str
    upload_start_time: float
    upload_sent_time: float
    status: str

@app.get("/")
async def home():
    """Home endpoint"""
    return {
        "message": "Content Indexing Service",
        "status": "running",
        "version": "1.0.0"
    }

@app.get("/health")
async def health():
    """Health check endpoint"""
    return {"status": "healthy"}

@app.post("/upload", response_model=UploadResponse)
async def upload_video(
    file: UploadFile = File(..., description="Video or audio file to upload"),
    user_id: Optional[str] = None
):
    """
    Upload a video or audio file for indexing.
    
    The file will be:
    1. Saved to tmp folder with UUID name
    2. Converted to mp3/mp4 if needed (via ffmpeg)
    3. Sent to Kafka for indexing job processing
    """
    upload_start_time = time.time()
    
    # Generate UUID for file
    file_id = str(uuid.uuid4())
    file_ext = Path(file.filename).suffix.lower() if file.filename else ".tmp"
    
    # Determine target format based on content type
    if file.content_type and "video" in file.content_type:
        target_ext = ".mp4"
    elif file.content_type and "audio" in file.content_type:
        target_ext = ".mp3"
    else:
        # Default based on extension
        if file_ext in [".mp4", ".avi", ".mov", ".mkv", ".webm"]:
            target_ext = ".mp4"
        elif file_ext in [".mp3", ".wav", ".flac", ".aac", ".ogg"]:
            target_ext = ".mp3"
        else:
            target_ext = ".mp4"  # Default to video format
    
    # Save file with UUID name
    file_path = TMP_DIR / f"{file_id}{target_ext}"
    
    try:
        # Save uploaded file
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)
        
        # If file needs conversion, that would happen here (ffmpeg)
        # For now, we'll assume the file is already in the right format
        # or conversion happens in the consumer
        
        upload_sent_time = time.time()
        
        # Generate message ID
        message_id = str(uuid.uuid4())
        
        # Send to Kafka (run in thread pool since it's blocking)
        import asyncio
        await asyncio.get_event_loop().run_in_executor(
            None,
            send_indexing_job,
            message_id,
            str(file_path.absolute()),
            upload_start_time,
            upload_sent_time,
            user_id or str(uuid.uuid4())
        )
        
        return UploadResponse(
            message_id=message_id,
            file_path=str(file_path),
            upload_start_time=upload_start_time,
            upload_sent_time=upload_sent_time,
            status="queued"
        )
    
    except Exception as e:
        # Clean up file on error
        if file_path.exists():
            file_path.unlink()
        raise HTTPException(status_code=500, detail=f"Error processing upload: {str(e)}")

@app.get("/clips")
async def get_clips(
    video_id: Optional[str] = None,
    user_id: Optional[str] = None,
    limit: int = 100
):
    """Get indexed video clips with optional filtering"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        query = "SELECT * FROM video_clips WHERE 1=1"
        params = []
        
        if video_id:
            query += " AND video_id = %s"
            params.append(video_id)
        
        if user_id:
            query += " AND user_id = %s"
            params.append(user_id)
        
        query += " ORDER BY created_at DESC LIMIT %s"
        params.append(limit)
        
        cursor.execute(query, params)
        columns = [desc[0] for desc in cursor.description]
        results = [dict(zip(columns, row)) for row in cursor.fetchall()]
        
        return {"clips": results, "count": len(results)}
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching clips: {str(e)}")
    finally:
        conn.close()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5001, reload=True)

