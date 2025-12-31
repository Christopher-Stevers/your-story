"""
Zip file handling utilities for extracting and processing zip archives.
"""
import zipfile
from pathlib import Path
from typing import List
from image_utils import is_image_file, is_video_file


def is_zip_file(file_path: str) -> bool:
    """
    Check if a file is a zip archive.
    
    Args:
        file_path: Path to the file or filename
    
    Returns:
        bool: True if file is a zip archive
    """
    path = Path(file_path)
    ext = path.suffix.lower()
    return ext == '.zip'


def extract_zip(zip_path: str, output_dir: Path) -> List[Path]:
    """
    Extract a zip file and return list of extracted file paths.
    
    Only extracts files that are images or videos. Skips other file types
    and directories. Returns absolute paths to extracted files.
    
    Args:
        zip_path: Path to the zip file
        output_dir: Directory to extract files to
    
    Returns:
        List[Path]: List of paths to extracted files (images and videos only)
    
    Raises:
        Exception: If extraction fails
    """
    print(f"Extracting zip file: {zip_path}")
    zip_path_obj = Path(zip_path)
    output_dir_obj = Path(output_dir)
    
    if not zip_path_obj.exists():
        raise Exception(f"Zip file not found: {zip_path}")
    
    # Ensure output directory exists
    output_dir_obj.mkdir(parents=True, exist_ok=True)
    
    extracted_files = []
    print(f"Extracting zip file: {zip_path}")
    try:
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            # Get list of all files in zip
            file_list = zip_ref.namelist()
            
            for file_name in file_list:
                # Skip directories
                if file_name.endswith('/'):
                    continue
                
                # Check if file is an image or video
                if is_image_file(file_name) or is_video_file(file_name):
                    try:
                        # Extract file
                        zip_ref.extract(file_name, output_dir_obj)
                        
                        # Get full path to extracted file
                        extracted_path = output_dir_obj / file_name
                        
                        # Handle nested directories in zip
                        if extracted_path.exists():
                            extracted_files.append(extracted_path.resolve())
                        else:
                            print(f"Warning: Extracted file not found at {extracted_path}")
                    
                    except Exception as e:
                        print(f"Warning: Failed to extract {file_name}: {e}")
                        continue
                else:
                    print(f"Info: Skipping non-media file: {file_name}")
        
        return extracted_files
    
    except zipfile.BadZipFile:
        raise Exception(f"Invalid zip file: {zip_path}")
    except Exception as e:
        raise Exception(f"Failed to extract zip file: {str(e)}")

