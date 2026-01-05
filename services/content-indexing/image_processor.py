"""
Image processing module for object detection and metadata extraction.

This module handles:
- Object detection per image
- Description generation
- Image storage and database saving
"""
from pathlib import Path
import uuid
from typing import Dict, Optional
from image_utils import convert_to_webp, extract_image_metadata
from video_processor import generate_description

# Optional imports for image processing
try:
    import cv2
    import numpy as np
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False
    print("Warning: opencv-python not available. Some features may not work.")

try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    YOLO_AVAILABLE = False
    print("Warning: ultralytics not available. Object detection will be skipped.")

try:
    from realesrgan import RealESRGANer
    REALESRGAN_AVAILABLE = True
except ImportError:
    REALESRGAN_AVAILABLE = False
    print("Warning: realesrgan not available. Image upscaling will use OpenCV if needed.")

try:
    import openai
    OPENAI_AVAILABLE = True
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


def extract_objects_from_image(image_path: str) -> list:
    """
    Extract objects from an image using YOLOv8.
    
    Args:
        image_path: Path to image file
    
    Returns:
        List of detected object labels (top 5 most common)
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
        
        # Read image
        print(f"Reading image: {image_path}", flush=True)
        img = cv2.imread(image_path)
        if img is None:
            print(f"Warning: Could not read image {image_path}", flush=True)
            return []
        
        # Run object detection
        results = model(img, verbose=False)
        
        all_objects = []
        for result in results:
            for box in result.boxes:
                class_id = int(box.cls[0])
                class_name = model.names[class_id]
                all_objects.append(class_name)
        
        # Count object occurrences and return top 5
        from collections import Counter
        object_counts = Counter(all_objects)
        top_objects = [obj for obj, count in object_counts.most_common(5)]
        
        return top_objects
    
    except Exception as e:
        print(f"Error extracting objects from image: {e}", flush=True)
        import traceback
        traceback.print_exc()
        return []


def process_image(file_path: str, user_id: str, image_id: str) -> Dict:
    """
    Process an image file and extract metadata.
    
    Full pipeline:
    1. Convert to WebP if needed
    2. Extract objects using YOLO
    3. Generate description using LLM
    4. Save to database as single "clip" entry
    
    Args:
        file_path: Path to the image file (should be WebP after conversion)
        user_id: User identifier
        image_id: Image identifier
    
    Returns:
        Dictionary with clip data ready for database storage
    """
    print(f"Processing image: {file_path}")
    
    # Setup directories
    images_dir = Path("tmp/images")
    images_dir.mkdir(parents=True, exist_ok=True)
    thumbnails_dir = Path("tmp/thumbnails")
    thumbnails_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        # Generate clip ID
        clip_id = str(uuid.uuid4())
        
        # Image is already converted to WebP, so we can use it directly
        # But we'll copy it to the images directory with the clip ID
        image_filename = f"{clip_id}.webp"
        image_path = images_dir / image_filename
        
        # Copy the file (it's already in WebP format)
        import shutil
        shutil.copy2(file_path, image_path)
        
        # Extract objects
        objects = extract_objects_from_image(str(image_path))
        print(f"  Detected objects: {objects}")
        
        # Generate description
        description = generate_description(objects, actions=None)
        print(f"  Description: {description}")
        
        # For images, the thumbnail is the image itself (or we can create a smaller version)
        # For now, we'll use the image path as thumbnail
        thumbnail_path = str(image_path.absolute())
        
        # Prepare clip data (image_clips doesn't have time-based fields)
        clip_data = {
            "clip_id": clip_id,
            "image_id": image_id,
            "user_id": user_id,
            "storage_path": str(image_path.absolute()),
            "objects": objects,
            "actions": [],  # Action recognition not applicable for static images
            "scenes": [],  # Scene tags not implemented yet
            "audio_tags": [],  # Audio classification not applicable for images
            "description": description,
            "thumbnail_path": thumbnail_path
        }
        
        # Save to database using save_image_clip (to be created in db_client)
        from db_client import save_image_clip
        save_image_clip(clip_data)
        print(f"  Saved image clip {clip_id} to database")
        
        return clip_data
    
    except Exception as e:
        print(f"Error processing image: {e}")
        import traceback
        traceback.print_exc()
        raise

