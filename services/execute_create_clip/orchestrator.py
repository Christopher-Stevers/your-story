"""
Orchestration logic to coordinate content-planning and video-editing services.
"""
import httpx
import uuid
import json
from typing import Dict, Optional
from pathlib import Path
import tempfile
import os
from plan_converter import convert_plan_to_prompt
from email_service import send_video_email, send_error_email

# Service URLs
CONTENT_PLANNING_URL = os.getenv("CONTENT_PLANNING_URL", "http://localhost:5003")
VIDEO_EDITING_URL = os.getenv("VIDEO_EDITING_URL", "http://localhost:5000")
CONTENT_INDEXING_URL = os.getenv("CONTENT_INDEXING_URL", "http://localhost:5001")


async def create_clip_job(
    business_name: str,
    business_description: str,
    business_type: Optional[str],
    target_audience: Optional[str],
    video_aims: str,
    email: str,
    user_id: Optional[str] = None
) -> Dict:
    """
    Orchestrate the full process of creating a video clip:
    1. Create business in content-planning service
    2. Generate plan
    3. Convert plan to prompt
    4. Execute plan via video-editing service
    5. Send email with video
    
    Args:
        business_name: Name of the business
        business_description: Description of the business
        business_type: Type of business (optional)
        target_audience: Target audience (optional)
        video_aims: User's prompt for the video plan
        email: Email address to send the video to
        user_id: Optional user ID (generates one if not provided)
    
    Returns:
        Dict with job_id and initial status
    """
    if not user_id:
        user_id = str(uuid.uuid4())
    
    job_id = str(uuid.uuid4())
    
    try:
        # Step 1: Create business
        async with httpx.AsyncClient(timeout=30.0) as client:
            business_response = await client.post(
                f"{CONTENT_PLANNING_URL}/businesses",
                params={"user_id": user_id},
                json={
                    "business_name": business_name,
                    "description": business_description,
                    "business_type": business_type,
                    "target_audience": target_audience,
                    "video_aims": video_aims
                }
            )
            business_response.raise_for_status()
            business_data = business_response.json()
            business_id = business_data["business_id"]
            
            # Step 2: Generate plan
            plan_response = await client.post(
                f"{CONTENT_PLANNING_URL}/plans/generate",
                params={"user_id": user_id},
                json={
                    "business_id": business_id,
                    "video_aims": video_aims
                }
            )
            plan_response.raise_for_status()
            plan_data = plan_response.json()
            plan_json = plan_data["plan_json"]
            
            # Step 3: Convert plan to prompt
            prompt = convert_plan_to_prompt(plan_json)
            
            # Step 4: Execute plan via video-editing service
            # Note: The video-editing service expects two files and a string
            # For now, we'll create placeholder files or fetch from content-indexing
            # This is a simplified version - in production, you'd want to:
            # - Fetch actual video clips from content-indexing service
            # - Or allow users to upload source videos
            
            # Create temporary placeholder files for the video-editing service
            # In a real implementation, you'd fetch actual video files
            with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f1:
                f1.write("Video plan prompt")
                temp_file1 = f1.name
            
            with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f2:
                f2.write(json.dumps(plan_json, indent=2))
                temp_file2 = f2.name
            
            try:
                # Read file contents for multipart upload
                with open(temp_file1, 'rb') as file1, open(temp_file2, 'rb') as file2:
                    file1_content = file1.read()
                    file2_content = file2.read()
                
                # Call video-editing service with multipart form data
                files = {
                    'file1': ('plan.txt', file1_content, 'text/plain'),
                    'file2': ('plan.json', file2_content, 'application/json')
                }
                data = {
                    'some_string': prompt,
                    'default_output_file_name': 'output_video.mp4'
                }
                
                # Use multipart form data for the request
                editing_response = await client.post(
                    f"{VIDEO_EDITING_URL}/handle-chat-request",
                    files=files,
                    data=data,
                    timeout=300.0  # 5 minute timeout for video processing
                )
                editing_response.raise_for_status()
                editing_result = editing_response.json()
                
                # Extract output file path from response
                # The video-editing service uses MCP tools to create videos
                # The output file path should be in the final_response or we need to check a default location
                output_video_path = None
                
                # Check if the response contains a file path
                if "output_file" in editing_result:
                    output_video_path = editing_result["output_file"]
                elif "final_response" in editing_result:
                    # Try to extract file path from the final response text
                    final_response = editing_result.get("final_response", "")
                    # Look for file paths in the response (common patterns)
                    import re
                    path_patterns = [
                        r'output[_\s]*file[:\s]+([^\s\n]+\.(mp4|avi|mov|mkv))',
                        r'created[_\s]*at[:\s]+([^\s\n]+\.(mp4|avi|mov|mkv))',
                        r'file[:\s]+([^\s\n]+\.(mp4|avi|mov|mkv))',
                    ]
                    for pattern in path_patterns:
                        match = re.search(pattern, final_response, re.IGNORECASE)
                        if match:
                            output_video_path = match.group(1)
                            break
                
                # If we still don't have a path, check default output location
                if not output_video_path:
                    # Check common output locations
                    from pathlib import Path
                    default_outputs = [
                        Path("output_video.mp4"),
                        Path("tmp") / "output_video.mp4",
                        Path("tmp") / "videos" / "output_video.mp4",
                    ]
                    for default_path in default_outputs:
                        if default_path.exists():
                            output_video_path = str(default_path.absolute())
                            break
                
                # If we don't have a video path, we can't send it
                if not output_video_path:
                    # For now, send an email explaining the situation
                    # In production, you'd want better error handling
                    await send_video_email(
                        to_email=email,
                        video_path="",  # Empty path - will send text-only email
                        subject="Video Creation Status",
                        body=f"Your video plan has been processed. However, the output file path could not be determined.\n\n"
                             f"Plan: {video_aims}\n\n"
                             f"Service Response: {editing_result.get('final_response', 'No response')}\n\n"
                             f"Please check the video-editing service logs or contact support."
                    )
                    return {
                        "job_id": job_id,
                        "status": "completed",
                        "message": "Video processed but file path not found. Email sent with details.",
                        "email": email
                    }
                
                # Step 5: Send email with video
                await send_video_email(
                    to_email=email,
                    video_path=output_video_path,
                    subject="Your Video is Ready!",
                    body=f"Your video has been created based on your plan: {video_aims}\n\nPlease find the video attached."
                )
                
                return {
                    "job_id": job_id,
                    "status": "completed",
                    "message": "Video created and sent successfully",
                    "email": email
                }
            finally:
                # Clean up temp files
                try:
                    os.unlink(temp_file1)
                    os.unlink(temp_file2)
                except:
                    pass
                    
    except httpx.HTTPStatusError as e:
        error_msg = f"HTTP error from service: {e.response.status_code} - {e.response.text}"
        try:
            await send_error_email(email, error_msg)
        except:
            pass
        raise Exception(error_msg)
    except Exception as e:
        error_msg = f"Error creating video: {str(e)}"
        try:
            await send_error_email(email, error_msg)
        except:
            pass
        raise Exception(error_msg)


async def get_available_clips(user_id: Optional[str] = None) -> list:
    """
    Fetch available video clips from content-indexing service.
    
    Args:
        user_id: Optional user ID to filter clips
    
    Returns:
        List of available clips
    """
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            params = {}
            if user_id:
                params["user_id"] = user_id
            
            response = await client.get(
                f"{CONTENT_INDEXING_URL}/clips",
                params=params
            )
            response.raise_for_status()
            return response.json()
    except Exception as e:
        print(f"Error fetching clips: {e}")
        return []

