"""
Image utility functions for format conversion and metadata extraction.
"""
import os
from pathlib import Path
from typing import Dict
from PIL import Image

# Supported image formats
IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.tiff', '.tif', '.ico', '.svg'}
IMAGE_MIME_TYPES = {
    'image/jpeg', 'image/jpg', 'image/png', 'image/gif', 'image/bmp',
    'image/webp', 'image/tiff', 'image/x-icon', 'image/svg+xml'
}

# Supported video formats (for reference)
VIDEO_EXTENSIONS = {'.mp4', '.avi', '.mov', '.mkv', '.webm', '.flv', '.wmv', '.m4v', '.3gp'}
VIDEO_MIME_TYPES = {
    'video/mp4', 'video/avi', 'video/quicktime', 'video/x-matroska',
    'video/webm', 'video/x-flv', 'video/x-ms-wmv', 'video/3gpp'
}


def is_image_file(file_path: str) -> bool:
    """
    Check if a file is an image based on extension and/or MIME type.
    
    Args:
        file_path: Path to the file or filename
    
    Returns:
        bool: True if file is an image
    """
    path = Path(file_path)
    ext = path.suffix.lower()
    return ext in IMAGE_EXTENSIONS


def is_video_file(file_path: str) -> bool:
    """
    Check if a file is a video based on extension.
    
    Args:
        file_path: Path to the file or filename
    
    Returns:
        bool: True if file is a video
    """
    path = Path(file_path)
    ext = path.suffix.lower()
    return ext in VIDEO_EXTENSIONS


def convert_to_webp(input_path: str, output_path: str, quality: int = 85) -> bool:
    """
    Convert any image format to WebP format.
    
    Uses PIL/Pillow to convert images. Handles various input formats
    including JPEG, PNG, GIF, BMP, TIFF, etc.
    
    Args:
        input_path: Path to input image file
        output_path: Path to output WebP file
        quality: WebP quality (1-100, default: 85)
    
    Returns:
        bool: True if conversion successful
    
    Raises:
        Exception: If conversion fails
    """
    input_path_obj = Path(input_path)
    output_path_obj = Path(output_path)
    
    # Ensure output directory exists
    output_path_obj.parent.mkdir(parents=True, exist_ok=True)
    
    # Check if already WebP
    if input_path_obj.suffix.lower() == '.webp':
        # Verify it's a valid WebP by trying to open it
        try:
            with Image.open(input_path) as img:
                img.verify()
            # Valid WebP, just copy it
            import shutil
            shutil.copy2(input_path, output_path)
            return True
        except Exception:
            # If verification fails, try conversion
            pass
    
    try:
        # Open and convert image
        with Image.open(input_path) as img:
            # Convert RGBA to RGB if necessary (WebP supports both, but we'll use RGB for consistency)
            if img.mode in ('RGBA', 'LA', 'P'):
                # Convert to RGB, handling transparency
                rgb_img = Image.new('RGB', img.size, (255, 255, 255))
                if img.mode == 'P':
                    img = img.convert('RGBA')
                if img.mode in ('RGBA', 'LA'):
                    rgb_img.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
                else:
                    rgb_img.paste(img)
                img = rgb_img
            elif img.mode != 'RGB':
                img = img.convert('RGB')
            
            # Save as WebP
            img.save(output_path, 'WEBP', quality=quality, method=6)
        
        # Verify output file exists and is valid
        if output_path_obj.exists() and output_path_obj.stat().st_size > 0:
            return True
        else:
            raise Exception("Conversion completed but output file is invalid")
    
    except FileNotFoundError:
        raise Exception(f"Input file not found: {input_path}")
    except Exception as e:
        raise Exception(f"Image conversion failed: {str(e)}")


def extract_image_metadata(image_path: str) -> Dict[str, any]:
    """
    Extract image metadata using PIL.
    
    Args:
        image_path: Path to image file
    
    Returns:
        Dictionary with metadata:
            - width: Image width in pixels
            - height: Image height in pixels
            - file_size: File size in bytes
            - format: Image format (e.g., 'JPEG', 'PNG', 'WEBP')
    
    Raises:
        Exception: If metadata extraction fails
    """
    try:
        image_path_obj = Path(image_path)
        
        if not image_path_obj.exists():
            raise Exception(f"Image file not found: {image_path}")
        
        # Get file size
        file_size = image_path_obj.stat().st_size
        
        # Open image and get dimensions
        with Image.open(image_path) as img:
            width, height = img.size
            format_name = img.format or 'UNKNOWN'
        
        return {
            'width': width,
            'height': height,
            'file_size': file_size,
            'format': format_name
        }
    
    except Exception as e:
        raise Exception(f"Failed to extract image metadata: {str(e)}")

