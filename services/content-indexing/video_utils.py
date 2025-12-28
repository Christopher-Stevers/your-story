"""
Video utility functions for format conversion and metadata extraction.
"""
import subprocess
import json
import os
from pathlib import Path
from typing import Dict, Optional


def convert_to_mp4(input_path: str, output_path: str) -> bool:
    """
    Convert video to MP4 format.
    
    First tries fast container conversion (no re-encoding).
    Falls back to full conversion if fast conversion fails.
    
    Args:
        input_path: Path to input video file
        output_path: Path to output MP4 file
    
    Returns:
        bool: True if conversion successful
    
    Raises:
        Exception: If conversion fails
    """
    input_path_obj = Path(input_path)
    output_path_obj = Path(output_path)
    
    # Ensure output directory exists
    output_path_obj.parent.mkdir(parents=True, exist_ok=True)
    
    # Check if already MP4
    if input_path_obj.suffix.lower() == '.mp4':
        # Verify it's a valid MP4 by checking with ffprobe
        try:
            result = subprocess.run(
                ['ffprobe', '-v', 'error', '-select_streams', 'v:0', 
                 '-show_entries', 'stream=codec_name', '-of', 'json', input_path],
                capture_output=True,
                text=True,
                check=True
            )
            probe_data = json.loads(result.stdout)
            if probe_data.get('streams') and len(probe_data['streams']) > 0:
                # Valid video file, just copy it
                import shutil
                shutil.copy2(input_path, output_path)
                return True
        except:
            # If probe fails, try conversion
            pass
    
    # Try fast conversion first (container change only)
    try:
        result = subprocess.run(
            ['ffmpeg', '-i', input_path, '-c', 'copy', '-y', output_path],
            capture_output=True,
            text=True,
            timeout=30,
            check=True
        )
        # Verify output file exists and is valid
        if output_path_obj.exists() and output_path_obj.stat().st_size > 0:
            return True
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError, FileNotFoundError):
        # Fast conversion failed, try full conversion
        pass
    
    # Full conversion with re-encoding
    try:
        result = subprocess.run(
            ['ffmpeg', '-i', input_path, '-c:v', 'libx264', '-c:a', 'aac', 
             '-preset', 'fast', '-y', output_path],
            capture_output=True,
            text=True,
            timeout=300,  # 5 minutes max for full conversion
            check=True
        )
        if output_path_obj.exists() and output_path_obj.stat().st_size > 0:
            return True
        else:
            raise Exception("Conversion completed but output file is invalid")
    except subprocess.TimeoutExpired:
        raise Exception("Video conversion timed out")
    except subprocess.CalledProcessError as e:
        raise Exception(f"Video conversion failed: {e.stderr}")
    except FileNotFoundError:
        raise Exception("ffmpeg not found. Please install ffmpeg.")


def extract_video_metadata(video_path: str) -> Dict[str, any]:
    """
    Extract video metadata using ffprobe.
    
    Args:
        video_path: Path to video file
    
    Returns:
        Dictionary with metadata:
            - duration_seconds: Duration in seconds
            - width: Video width in pixels
            - height: Video height in pixels
            - file_size: File size in bytes
    
    Raises:
        Exception: If metadata extraction fails
    """
    try:
        result = subprocess.run(
            ['ffprobe', '-v', 'error', '-show_entries',
             'format=duration,size:stream=width,height', '-of', 'json', video_path],
            capture_output=True,
            text=True,
            check=True,
            timeout=10
        )
        
        data = json.loads(result.stdout)
        
        format_info = data.get('format', {})
        streams = data.get('streams', [])
        
        # Get video stream (first video stream)
        video_stream = None
        for stream in streams:
            if stream.get('codec_type') == 'video':
                video_stream = stream
                break
        
        duration = float(format_info.get('duration', 0))
        file_size = int(format_info.get('size', 0))
        width = int(video_stream.get('width', 0)) if video_stream else 0
        height = int(video_stream.get('height', 0)) if video_stream else 0
        
        return {
            'duration_seconds': duration,
            'width': width,
            'height': height,
            'file_size': file_size
        }
    
    except subprocess.TimeoutExpired:
        raise Exception("Metadata extraction timed out")
    except subprocess.CalledProcessError as e:
        raise Exception(f"Metadata extraction failed: {e.stderr}")
    except FileNotFoundError:
        raise Exception("ffprobe not found. Please install ffmpeg.")
    except (json.JSONDecodeError, KeyError, ValueError) as e:
        raise Exception(f"Failed to parse metadata: {str(e)}")

