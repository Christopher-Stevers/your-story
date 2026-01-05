"""
Content Indexing Service - FastAPI server for video/audio upload and indexing.

This service accepts video/audio uploads, converts them to standard formats,
and sends indexing jobs to Kafka for processing.
"""
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from contextlib import asynccontextmanager
from pathlib import Path
import uuid
import os
import time
import sys
import traceback
from typing import Optional, List
import asyncio
import threading
from shared.utils import load_env

load_env()
from shared.db import init_db
from shared.kafka import send_indexing_job, get_consumer, run_consumer
from db_client import save_video, save_image, get_clips as query_clips
from video_utils import convert_to_mp4, extract_video_metadata
from image_utils import convert_to_webp, extract_image_metadata, is_image_file, is_video_file
from zip_handler import extract_zip, is_zip_file
from kafka_consumer import process_message
from constants import consumer_count
# Load environment variables

# Configuration
TMP_DIR = Path("tmp")
TMP_DIR.mkdir(exist_ok=True)
VIDEOS_DIR = TMP_DIR / "videos"
VIDEOS_DIR.mkdir(exist_ok=True)
IMAGES_DIR = TMP_DIR / "images"
IMAGES_DIR.mkdir(exist_ok=True)
ZIP_EXTRACT_DIR = TMP_DIR / "zip_extracts"
ZIP_EXTRACT_DIR.mkdir(exist_ok=True)
STATIC_DIR = Path(__file__).parent / "static"
STATIC_DIR.mkdir(exist_ok=True)

# Global variables for Kafka consumer thread
_consumer_thread: Optional[threading.Thread] = None
_consumer_running = False
_consumer_instance = None

def _consumer_worker():
    """Worker function that runs the Kafka consumer in a background thread."""
    global _consumer_running, _consumer_instance
    _consumer_instance = None
    
    max_retries = 5
    retry_delay = 5  # seconds
    
    for attempt in range(max_retries):
        try:
            # Check if we should stop before retrying (only after first attempt)
            if attempt > 0 and not _consumer_running:
                print("Stop flag set, exiting consumer worker", flush=True)
                break
                
            print(f"Initializing Kafka consumer (attempt {attempt + 1}/{max_retries})...", flush=True)
            _consumer_instance = get_consumer()
            _consumer_running = True
            print("Kafka consumer thread started successfully", flush=True)
            
            # Create a stop flag function that checks the global flag
            def should_stop():
                return not _consumer_running
            
            # Run the consumer loop - this will block until stop_flag is True or an error occurs

            # Start multiple consumers in separate threads/processes equal to consumer_count
            consumer_threads = []

            def run_single_consumer(idx):
                try:
                    print(f"Running consumer {idx}", flush=True)
                    consumer = get_consumer()
                    print(f"Consumer {idx} created successfully", flush=True)
                    run_consumer(consumer, process_message, stop_flag=should_stop)
                    print(f"Consumer {idx} exited normally", flush=True)
                except Exception as e:
                    print(f"Error in consumer {idx}: {e}", flush=True)
                    traceback.print_exc()
                    sys.stderr.flush()

            print(f"Starting {consumer_count} consumer threads...", flush=True)
            for _i in range(consumer_count):
                t = threading.Thread(target=run_single_consumer, args=(_i,), daemon=True)
                consumer_threads.append(t)
                t.start()
                # Small delay to ensure thread starts and prints before next one
                time.sleep(0.01)
            
            print(f"All {consumer_count} consumer threads started. Waiting for them to finish...", flush=True)
            
            # Wait for all threads to finish
            for t in consumer_threads:
                t.join()
            # If we get here, the consumer loop exited normally (stop_flag was set)
            print("Consumer loop exited normally", flush=True)
            break
            
        except KeyboardInterrupt:
            print("Consumer worker interrupted", flush=True)
            break
        except Exception as e:
            # Log the error but don't crash the main process
            error_msg = str(e)
            print(f"Error in consumer worker (attempt {attempt + 1}/{max_retries}): {error_msg}", flush=True, file=sys.stderr)
            
            # Clean up failed consumer instance
            if _consumer_instance:
                try:
                    _consumer_instance.close()
                except Exception:
                    pass
                _consumer_instance = None
            
            # If this was the last attempt or we should stop, exit
            if attempt == max_retries - 1:
                import traceback
                traceback.print_exc(file=sys.stderr)
                sys.stderr.flush()
                print("Max retries reached, giving up on Kafka consumer", flush=True)
                break
            
            # Check if we should stop before retrying
            if not _consumer_running:
                print("Stop flag set, exiting consumer worker", flush=True)
                break
            
            # Wait before retrying
            print(f"Retrying in {retry_delay} seconds...", flush=True)
            import time
            for _ in range(retry_delay):
                if not _consumer_running:
                    break
                time.sleep(1)
    
    # Final cleanup
    if _consumer_instance:
        try:
            _consumer_instance.close()
        except Exception as e:
            print(f"Error closing consumer in cleanup: {e}", flush=True)
    
    _consumer_running = False
    _consumer_instance = None
    print("Kafka consumer thread stopped", flush=True)

def start_kafka_consumer():
    """Start the Kafka consumer in a background thread."""
    global _consumer_thread, _consumer_running
    if _consumer_running:
        print("Kafka consumer is already running", flush=True)
        return
    
    print("Starting Kafka consumer...", flush=True)
    _consumer_thread = threading.Thread(target=_consumer_worker, daemon=True)
    _consumer_thread.start()
    print("Kafka consumer started in background thread", flush=True)

def stop_kafka_consumer():
    """Stop the Kafka consumer."""
    global _consumer_running, _consumer_instance
    if not _consumer_running:
        return
    
    print("Stopping Kafka consumer...", flush=True)
    _consumer_running = False
    
    # Close the consumer instance if it exists
    if _consumer_instance:
        try:
            _consumer_instance.close()
        except Exception as e:
            print(f"Error closing consumer: {e}", flush=True)
    
    # Wait for thread to finish (with timeout)
    if _consumer_thread and _consumer_thread.is_alive():
        _consumer_thread.join(timeout=5)
    
    print("Kafka consumer stopped", flush=True)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for FastAPI app."""
    # Startup: Initialize database and start Kafka consumer
    init_db()
    start_kafka_consumer()
    
    yield
    
    # Shutdown: Stop Kafka consumer
    stop_kafka_consumer()

app = FastAPI(
    title="Content Indexing API",
    description="Service for uploading and indexing video/audio/image content",
    version="1.0.0",
    lifespan=lifespan
)

# Mount static files directory
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

class UploadResponse(BaseModel):
    """Response model for upload endpoint"""
    message_id: Optional[str] = None
    video_id: Optional[str] = None
    image_id: Optional[str] = None
    file_path: Optional[str] = None
    upload_start_time: float
    upload_sent_time: float
    status: str
    content_type: Optional[str] = None
    files_processed: Optional[int] = None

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
    return {"status": "overweight"}

async def process_single_file(
    file_path: Path,
    original_filename: str,
    user_id: str,
    upload_start_time: float
) -> dict:
    """
    Process a single file (image or video) and return upload result.
    
    Returns dict with message_id, content_id (video_id or image_id), file_path, content_type
    """
    file_ext = Path(original_filename).suffix.lower()
    file_id = str(uuid.uuid4())
    
    if is_image_file(original_filename):
        # Process as image
        image_id = file_id
        temp_file_path = IMAGES_DIR / f"{image_id}_temp{file_ext}"
        webp_file_path = IMAGES_DIR / f"{image_id}.webp"
        
        try:
            # Convert to WebP
            await asyncio.get_event_loop().run_in_executor(
                None,
                convert_to_webp,
                str(file_path),
                str(webp_file_path)
            )
            
            # Extract metadata
            metadata = await asyncio.get_event_loop().run_in_executor(
                None,
                extract_image_metadata,
                str(webp_file_path)
            )
            
            # Create image record in database
            image_data = {
                "image_id": image_id,
                "user_id": user_id,
                "original_filename": original_filename,
                "storage_path": str(webp_file_path.absolute()),
                "file_size": metadata.get("file_size", 0),
                "width": metadata.get("width", 0),
                "height": metadata.get("height", 0)
            }
            
            await asyncio.get_event_loop().run_in_executor(
                None,
                save_image,
                image_data
            )
            
            upload_sent_time = time.time()
            message_id = str(uuid.uuid4())
            
            # Send to Kafka
            await asyncio.get_event_loop().run_in_executor(
                None,
                send_indexing_job,
                message_id,
                "",  # video_id not used for images
                str(webp_file_path.absolute()),
                upload_start_time,
                upload_sent_time,
                user_id,
                None,  # topic
                "image",  # content_type
                image_id  # image_id
            )
            
            return {
                "message_id": message_id,
                "image_id": image_id,
                "file_path": str(webp_file_path),
                "content_type": "image"
            }
        
        except Exception as e:
            if webp_file_path.exists():
                webp_file_path.unlink()
            raise Exception(f"Error processing image: {str(e)}")
    
    elif is_video_file(original_filename):
        # Process as video
        video_id = file_id
        temp_file_path = VIDEOS_DIR / f"{video_id}_temp{file_ext}"
        mp4_file_path = VIDEOS_DIR / f"{video_id}.mp4"
        
        try:
            # Convert to MP4
            await asyncio.get_event_loop().run_in_executor(
                None,
                convert_to_mp4,
                str(file_path),
                str(mp4_file_path)
            )
            
            # Extract metadata
            metadata = await asyncio.get_event_loop().run_in_executor(
                None,
                extract_video_metadata,
                str(mp4_file_path)
            )
            
            # Create video record in database
            video_data = {
                "video_id": video_id,
                "user_id": user_id,
                "original_filename": original_filename,
                "storage_path": str(mp4_file_path.absolute()),
                "file_size": metadata.get("file_size", 0),
                "duration_seconds": metadata.get("duration_seconds", 0)
            }
            
            await asyncio.get_event_loop().run_in_executor(
                None,
                save_video,
                video_data
            )
            
            upload_sent_time = time.time()
            message_id = str(uuid.uuid4())
            
            # Send to Kafka
            await asyncio.get_event_loop().run_in_executor(
                None,
                send_indexing_job,
                message_id,
                video_id,
                str(mp4_file_path.absolute()),
                upload_start_time,
                upload_sent_time,
                user_id,
                None,  # topic
                "video"  # content_type
            )
            
            return {
                "message_id": message_id,
                "video_id": video_id,
                "file_path": str(mp4_file_path),
                "content_type": "video"
            }
        
        except Exception as e:
            if mp4_file_path.exists():
                mp4_file_path.unlink()
            raise Exception(f"Error processing video: {str(e)}")
    
    else:
        raise Exception(f"Unsupported file type: {original_filename}")


@app.post("/upload", response_model=UploadResponse)
async def upload_file(
    file: UploadFile = File(..., description="Image, video, or zip file to upload"),
    user_id: Optional[str] = None
):
    """
    Upload an image, video, or zip file for indexing.
    
    Supports:
    - Individual image files (converted to WebP)
    - Individual video files (converted to MP4)
    - Zip files containing multiple images/videos (extracted and processed individually)
    
    The files will be:
    1. Converted to standard formats (WebP for images, MP4 for videos)
    2. Metadata extracted
    3. Records created in database
    4. Sent to Kafka for indexing job processing
    """
    upload_start_time = time.time()
    user_id = user_id or str(uuid.uuid4())
    original_filename = file.filename or "unknown"
    
    # Save uploaded file temporarily
    temp_upload_path = TMP_DIR / f"upload_{uuid.uuid4()}{Path(original_filename).suffix}"
    
    try:
        # Save uploaded file
        with open(temp_upload_path, "wb") as f:
            content = await file.read()
            f.write(content)
        
        # Check if it's a zip file
        if is_zip_file(original_filename):
            # Extract zip and process each file
            extract_dir = ZIP_EXTRACT_DIR / str(uuid.uuid4())
            extracted_files = await asyncio.get_event_loop().run_in_executor(
                None,
                extract_zip,
                str(temp_upload_path),
                extract_dir
            )
            
            results = []
            for extracted_file in extracted_files:
                try:
                    result = await process_single_file(
                        extracted_file,
                        extracted_file.name,
                        user_id,
                        upload_start_time
                    )
                    results.append(result)
                except Exception as e:
                    print(f"Warning: Failed to process {extracted_file.name}: {e}")
                    continue
            
            # Clean up extracted files and directory
            for extracted_file in extracted_files:
                if extracted_file.exists():
                    extracted_file.unlink()
            
            # Try to remove the extraction directory if empty
            try:
                if extract_dir.exists():
                    extract_dir.rmdir()
            except:
                pass  # Directory not empty or already removed
            
            upload_sent_time = time.time()
            
            return UploadResponse(
                message_id=None,  # Multiple messages sent
                video_id=None,
                image_id=None,
                file_path=None,
                upload_start_time=upload_start_time,
                upload_sent_time=upload_sent_time,
                status="queued",
                content_type="mixed",
                files_processed=len(results)
            )
        
        else:
            # Process single file
            result = await process_single_file(
                temp_upload_path,
                original_filename,
                user_id,
                upload_start_time
            )
            
            upload_sent_time = time.time()
            
            return UploadResponse(
                message_id=result.get("message_id"),
                video_id=result.get("video_id"),
                image_id=result.get("image_id"),
                file_path=result.get("file_path"),
                upload_start_time=upload_start_time,
                upload_sent_time=upload_sent_time,
                status="queued",
                content_type=result.get("content_type"),
                files_processed=1
            )
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing upload: {str(e)}")
    finally:
        # Clean up temp upload file
        if temp_upload_path.exists():
            temp_upload_path.unlink()


@app.get("/upload")
async def upload_page():
    """Serve the HTML upload interface"""
    upload_html_path = STATIC_DIR / "upload.html"
    if upload_html_path.exists():
        return FileResponse(upload_html_path)
    else:
        raise HTTPException(status_code=404, detail="Upload page not found")

@app.get("/clips")
async def get_clips_endpoint(
    video_id: Optional[str] = None,
    user_id: Optional[str] = None,
    objects: Optional[str] = None,
    actions: Optional[str] = None,
    scenes: Optional[str] = None,
    audio_tags: Optional[str] = None,
    description_search: Optional[str] = None,
    min_duration_ms: Optional[int] = None,
    max_duration_ms: Optional[int] = None,
    limit: int = 100
):
    """
    Get indexed video clips with optional filtering for AI agent.
    
    Supports rich querying:
    - Filter by objects, actions, scenes, audio_tags (array containment)
    - Semantic search on description
    - Duration range filtering
    """
    try:
        # Parse array parameters (comma-separated or multiple values)
        objects_list = [o.strip() for o in objects.split(",")] if objects else None
        actions_list = [a.strip() for a in actions.split(",")] if actions else None
        scenes_list = [s.strip() for s in scenes.split(",")] if scenes else None
        audio_tags_list = [t.strip() for t in audio_tags.split(",")] if audio_tags else None
        
        result = await asyncio.get_event_loop().run_in_executor(
            None,
            query_clips,
            video_id,
            user_id,
            objects_list,
            actions_list,
            scenes_list,
            audio_tags_list,
            description_search,
            min_duration_ms,
            max_duration_ms,
            limit
        )
        
        return result
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching clips: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5001, reload=True)

