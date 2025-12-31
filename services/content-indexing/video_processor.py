"""
Video processing module for scene detection, object detection, and metadata extraction.

This module handles:
- Scene boundary detection
- Object detection per clip
- Action recognition (optional)
- Audio classification
- Description generation
- Thumbnail generation
"""
from pathlib import Path
import uuid
import subprocess
import json
from typing import List, Dict, Optional
from shared.db import save_video_clip

# Optional imports for video processing
try:
    import cv2
    import numpy as np
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False
    print("Warning: opencv-python not available. Some features may not work.")

# Optional imports - will fail gracefully if not installed
try:
    from scenedetect import VideoManager, SceneManager
    from scenedetect.detectors import ContentDetector
    SCENEDETECT_AVAILABLE = True
except ImportError:
    SCENEDETECT_AVAILABLE = False
    print("Warning: scenedetect not available. Scene detection will use fallback.")

try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    YOLO_AVAILABLE = False
    print("Warning: ultralytics not available. Object detection will be skipped.")

try:
    import openai
    OPENAI_AVAILABLE = True
    print("OpenAI available")
except ImportError:
    OPENAI_AVAILABLE = False
    print("Warning: openai not available. Description generation will use fallback.")

# Global model cache to avoid reloading on every call
_yolo_model: Optional[YOLO] = None
_yolo_model_loading = False

def _get_yolo_model():
    """
    Get or load the YOLO model (cached for reuse).
    
    Returns:
        YOLO model instance or None if loading fails
    """
    global _yolo_model, _yolo_model_loading
    
    if _yolo_model is not None:
        return _yolo_model
    
    if not YOLO_AVAILABLE:
        return None
    
    # Prevent multiple simultaneous loads
    if _yolo_model_loading:
        print("Warning: YOLO model is already being loaded, waiting...", flush=True)
        import time
        timeout = 30  # 30 second timeout
        start = time.time()
        while _yolo_model is None and (time.time() - start) < timeout:
            time.sleep(0.5)
        return _yolo_model
    
    _yolo_model_loading = True
    try:
        print("Loading YOLO model (this may take a moment on first run)...", flush=True)
        
        # Try to load the model - this will auto-download if needed
       
        model = YOLO(r'C:\Users\chris\.ultralytics\weights\yolov8n.pt')
        
        # Verify model loaded successfully
        if model is None:
            raise Exception("Model object is None after loading")
        
        print("YOLO model loaded successfully", flush=True)
        _yolo_model = model
        return model
        
    except Exception as e:
        error_msg = str(e)
        print(f"Error loading YOLO model: {error_msg}", flush=True)
        
        # Check for common issues
        if "download" in error_msg.lower() or "network" in error_msg.lower() or "connection" in error_msg.lower():
            print("Hint: Model download failed. Check your internet connection or download manually.", flush=True)
        elif "permission" in error_msg.lower() or "access" in error_msg.lower():
            print("Hint: Permission error. Check write permissions for model cache directory.", flush=True)
        elif "memory" in error_msg.lower() or "cuda" in error_msg.lower():
            print("Hint: Memory or CUDA error. Try using CPU mode or reduce batch size.", flush=True)
        
        import traceback
        traceback.print_exc()
        _yolo_model = None
        return None
    finally:
        _yolo_model_loading = False

def process_video(file_path: str, user_id: str, video_id: str) -> List[Dict]:
    """
    Process a video file and extract clips with metadata.
    
    Full pipeline:
    1. Detect scenes using PySceneDetect
    2. Fallback to uniform clips if no scenes detected
    3. For each clip:
       - Extract clip file
       - Extract objects using YOLO
       - Generate description using LLM
       - Generate thumbnail
       - Save to database
    
    Args:
        file_path: Path to the video file (should be MP4)
        user_id: User identifier
        video_id: Video identifier
    
    Returns:
        List of clip dictionaries ready for database storage
    """
    print(f"Processing video: {file_path}")
    
    # Setup directories
    clips_dir = Path("tmp/clips")
    clips_dir.mkdir(parents=True, exist_ok=True)
    thumbnails_dir = Path("tmp/thumbnails")
    thumbnails_dir.mkdir(parents=True, exist_ok=True)
    
    # Step 1: Detect scenes
    print("Detecting scenes")
    scenes = detect_scenes(file_path)
    print("Scenes detected", len(scenes))
    # Step 2: Fallback to uniform clips if no scenes detected
    if not scenes:
        print("No scenes detected, using uniform time slicing")
        scenes = create_uniform_clips(file_path, window_seconds=4)
    
    print(f"Found {len(scenes)} clips to process")
    
    processed_clips = []
    
    # Step 3: Process each clip
    for i, scene in enumerate(scenes):
        start_ms = scene["start_ms"]
        end_ms = scene["end_ms"]
        
        print(f"Processing clip {i+1}/{len(scenes)}: {start_ms}ms - {end_ms}ms")
        
        try:
            # Generate clip ID
            clip_id = str(uuid.uuid4())
            
            # Extract clip file
            clip_filename = f"{clip_id}.mp4"
            clip_path = clips_dir / clip_filename
            print("Extracting clip from ", clip_path)
            
            extract_clip(file_path, start_ms, end_ms, str(clip_path))
            print("Extracting objs from clip from object")
            
            # Extract objects
            objects = extract_objects(str(clip_path), 0, end_ms - start_ms)
            print(f"  Detected objects: {objects}")
            
            # Generate description
            description = generate_description(objects, actions=None)
            print(f"  Description: {description}")
            
            # Generate thumbnail (at clip midpoint)
            thumbnail_timestamp_ms = (start_ms + end_ms) // 2
            thumbnail_filename = f"{clip_id}.jpg"
            thumbnail_path = thumbnails_dir / thumbnail_filename
            thumbnail_result = generate_thumbnail(
                file_path,
                thumbnail_timestamp_ms,
                str(thumbnail_path)
            )
            
            # Prepare clip data
            clip_data = {
                "clip_id": clip_id,
                "video_id": video_id,
                "user_id": user_id,
                "storage_path": str(clip_path.absolute()),
                "start_time_ms": start_ms,
                "end_time_ms": end_ms,
                "objects": objects,
                "actions": [],  # Action recognition not implemented yet
                "scenes": [],  # Scene tags not implemented yet
                "audio_tags": [],  # Audio classification not implemented yet
                "description": description,
                "thumbnail_path": str(thumbnail_path.absolute()) if thumbnail_result else None
            }
            
            # Save to database
            save_video_clip(clip_data)
            processed_clips.append(clip_data)
            
            print(f"  Saved clip {clip_id} to database")
        
        except Exception as e:
            print(f"Error processing clip {i+1}: {e}")
            import traceback
            traceback.print_exc()
            # Continue with next clip
            continue
    
    print(f"Successfully processed {len(processed_clips)} clips from {file_path}")
    return processed_clips

def detect_scenes(video_path: str) -> List[Dict]:
    """
    Detect scene boundaries in a video using PySceneDetect.
    
    Returns list of scene dictionaries with start_ms and end_ms.
    """
    if not SCENEDETECT_AVAILABLE:
        return []
    
    try:
        video_manager = VideoManager([video_path])
        scene_manager = SceneManager()
        scene_manager.add_detector(ContentDetector())
        
        # Start detection
        video_manager.set_duration()
        video_manager.start()
        scene_manager.detect_scenes(frame_source=video_manager)
        
        # Get scene list
        scene_list = scene_manager.get_scene_list()
        
        # Convert to milliseconds
        scenes = []
        for i, (start_time, end_time) in enumerate(scene_list):
            start_ms = int(start_time.get_seconds() * 1000)
            end_ms = int(end_time.get_seconds() * 1000)
            scenes.append({
                "start_ms": start_ms,
                "end_ms": end_ms
            })
            print("Checking out one scene: {i} {start_ms} - {end_ms}")
        
        return scenes
    
    except Exception as e:
        print(f"Error detecting scenes: {e}")
        return []

def create_uniform_clips(video_path: str, window_seconds: int = 4) -> List[Dict]:
    """
    Create uniform time-sliced clips as fallback when scene detection fails.
    
    Args:
        video_path: Path to video file
        window_seconds: Duration of each clip in seconds (default: 4)
    
    Returns:
        List of clip dictionaries with start_ms and end_ms
    """
    try:
        # Get video duration using ffprobe
        result = subprocess.run(
            ['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
             '-of', 'json', video_path],
            capture_output=True,
            text=True,
            check=True
        )
        data = json.loads(result.stdout)
        duration_seconds = float(data.get('format', {}).get('duration', 0))
        duration_ms = int(duration_seconds * 1000)
        window_ms = window_seconds * 1000
        
        clips = []
        start_ms = 0
        
        while start_ms < duration_ms:
            end_ms = min(start_ms + window_ms, duration_ms)
            clips.append({
                "start_ms": start_ms,
                "end_ms": end_ms
            })
            start_ms = end_ms
        
        return clips
    
    except Exception as e:
        print(f"Error creating uniform clips: {e}")
        # Fallback: return single clip for entire video
        return [{"start_ms": 0, "end_ms": 10000}]


def extract_objects(video_path: str, start_ms: int, end_ms: int) -> List[str]:
    """
    Extract objects from video clip using YOLOv8.
    
    Processes frames at 1-2 fps and aggregates detected objects.
    
    Args:
        video_path: Path to video file
        start_ms: Start time in milliseconds
        end_ms: End time in milliseconds
    
    Returns:
        List of detected object labels (top 3-5 most common)
    """
    if not YOLO_AVAILABLE:
        return []
    
    if not CV2_AVAILABLE:
        return []
    
    try:
        # Get cached model (loads on first call)
        model = _get_yolo_model()
        if model is None:
            print("Warning: Could not load YOLO model, skipping object detection", flush=True)
            return []
        
        # Open video
        cap = cv2.VideoCapture(video_path)
        fps = cap.get(cv2.CAP_PROP_FPS)
        start_frame = int((start_ms / 1000) * fps)
        end_frame = int((end_ms / 1000) * fps)
        
        # Sample at 1-2 fps (every 0.5-1 second)
        sample_interval = max(1, int(fps / 2))  # 2 fps
        
        all_objects = []
        frame_count = 0
        
        cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)
        
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
            
            current_frame = int(cap.get(cv2.CAP_PROP_POS_FRAMES))
            if current_frame > end_frame:
                break
            
            # Sample every sample_interval frames
            if frame_count % sample_interval == 0:
                results = model(frame, verbose=False)
                for result in results:
                    for box in result.boxes:
                        class_id = int(box.cls[0])
                        class_name = model.names[class_id]
                        all_objects.append(class_name)
            
            frame_count += 1
        
        cap.release()
        
        # Count object occurrences and return top 5
        from collections import Counter
        object_counts = Counter(all_objects)
        top_objects = [obj for obj, count in object_counts.most_common(5)]
        
        return top_objects
    
    except Exception as e:
        print(f"Error extracting objects: {e}", flush=True)
        import traceback
        traceback.print_exc()
        return []

# Note: Action recognition and audio classification are optional features
# that can be added later. For now, these are placeholders.

def generate_description(objects: List[str], actions: Optional[List[str]] = None) -> str:
    """
    Generate a description from detected objects and actions using LLM.
    
    Uses deterministic prompts to avoid hallucination.
    
    Args:
        objects: List of detected objects
        actions: Optional list of detected actions
    
    Returns:
        Deterministic description optimized for semantic search
    """
    print("generating description")
    print("objects", len(objects))
    if not objects:
        return "A video clip."
    
    objects_str = ", ".join(objects)
    actions_str = ", ".join(actions) if actions else "none"
    
    if OPENAI_AVAILABLE:
        try:
            # Try to use OpenAI API if available
            # Note: This requires OPENAI_API_KEY environment variable
            client = openai.OpenAI()
            
            prompt = f"""Given these visual objects: [{objects_str}]

Describe what is happening in the clip in 1 sentence. Avoid imagination; only use the provided elements. Be specific and concise."""

            response = client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are a video description generator. Create concise, factual descriptions based only on provided objects and actions."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=50,
                temperature=0.3
            )
            
            description = response.choices[0].message.content.strip()
            return description
        
        except Exception as e:
            print(f"Error calling OpenAI API: {e}, using fallback")
            # Fall through to fallback
    
    # Fallback: Generate simple description from objects
    if "person" in objects:
        if "laptop" in objects or "computer" in objects:
            return f"A person using a computer with {', '.join([o for o in objects if o not in ['person', 'laptop', 'computer']])}."
        else:
            return f"A person with {', '.join([o for o in objects if o != 'person'])}."
    else:
        return f"A video clip showing {', '.join(objects)}."

def extract_clip(source_video: str, start_ms: int, end_ms: int, output_path: str) -> str:
    """
    Extract a video clip from source video using ffmpeg.
    
    Args:
        source_video: Path to source video file
        start_ms: Start time in milliseconds
        end_ms: End time in milliseconds
        output_path: Path to save extracted clip
    
    Returns:
        Path to extracted clip file
    """
    try:
        start_seconds = start_ms / 1000.0
        duration_seconds = (end_ms - start_ms) / 1000.0
        
        # Ensure output directory exists
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        
        result = subprocess.run(
            ['ffmpeg', '-i', source_video, '-ss', str(start_seconds),
             '-t', str(duration_seconds), '-c', 'copy', '-y', output_path],
            capture_output=True,
            text=True,
            check=True,
            timeout=60
        )
        
        if Path(output_path).exists():
            return output_path
        else:
            raise Exception("Clip extraction completed but output file not found")
    
    except subprocess.TimeoutExpired:
        raise Exception("Clip extraction timed out")
    except subprocess.CalledProcessError as e:
        raise Exception(f"Clip extraction failed: {e.stderr}")
    except FileNotFoundError:
        raise Exception("ffmpeg not found. Please install ffmpeg.")


def generate_thumbnail(video_path: str, timestamp_ms: int, output_path: str) -> Optional[str]:
    """
    Generate a thumbnail from a video at a specific timestamp.
    
    Args:
        video_path: Path to video file
        timestamp_ms: Timestamp in milliseconds
        output_path: Path to save thumbnail image
    
    Returns:
        Path to thumbnail image, or None if failed
    """
    try:
        timestamp_seconds = timestamp_ms / 1000.0
        
        # Ensure output directory exists
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        
        result = subprocess.run(
            ['ffmpeg', '-i', video_path, '-ss', str(timestamp_seconds),
             '-vframes', '1', '-y', output_path],
            capture_output=True,
            text=True,
            check=True,
            timeout=100
        )
        
        if Path(output_path).exists():
            return output_path
        else:
            return None
    
    except Exception as e:
        print(f"Error generating thumbnail: {e}")
        return None

