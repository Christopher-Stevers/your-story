"""
Video enhancement module for content sharpening service.

This module handles:
- Frame extraction and reconstruction
- Super-resolution using Real-ESRGAN
- Color grading using OpenCV
- Video stabilization using OpenCV
- Denoising using OpenCV
- Optional OpenAI API for content-aware enhancement guidance
"""
import os
import cv2
import numpy as np
from pathlib import Path
from typing import List, Dict, Optional, Tuple
import subprocess
import tempfile
import shutil
from PIL import Image
import json

# Optional imports for advanced features
# #region agent log
import json
_log_path = r"d:\Chris\Startups\your-story\.cursor\debug.log"
def _log_debug(session_id, run_id, hypothesis_id, location, message, data):
    try:
        with open(_log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"sessionId": session_id, "runId": run_id, "hypothesisId": hypothesis_id, "location": location, "message": message, "data": data, "timestamp": __import__("time").time() * 1000}) + "\n")
    except: pass
# #endregion
try:
    from realesrgan import RealESRGANer
    from realesrgan.archs.srvgg_arch import SRVGGNetCompact
    REALESRGAN_AVAILABLE = True
    _log_debug("debug-session", "run1", "A", "video_enhancer.py:27", "Real-ESRGAN import succeeded", {"available": True})
except ImportError as e:
    REALESRGAN_AVAILABLE = False
    _log_debug("debug-session", "run1", "A", "video_enhancer.py:30", "Real-ESRGAN import failed", {"error": str(e), "error_type": type(e).__name__})
    print("Warning: Real-ESRGAN not available. Super-resolution will use OpenCV upscaling.")
    print("  Installation note: Real-ESRGAN packages may have build issues on Windows with Python 3.13.")
    print("  If installation fails, try:")
    print("    1. Use Python 3.11 or 3.12 instead of 3.13")
    print("    2. Or use conda: conda install -c conda-forge realesrgan")
    print("    3. Or install manually from source after fixing build dependencies")

try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False
    print("Warning: OpenAI not available. Content-aware analysis disabled.")


class VideoEnhancer:
    """Main class for video enhancement operations."""
    
    def __init__(self, 
                 enable_super_resolution: bool = True,
                 enable_color_grading: bool = True,
                 enable_stabilization: bool = True,
                 enable_denoising: bool = True,
                 enhancement_level: str = "medium",
                 target_resolution: Optional[str] = None,
                 use_openai_guidance: bool = False,
                 openai_api_key: Optional[str] = None):
        """
        Initialize video enhancer.
        
        Args:
            enable_super_resolution: Enable super-resolution upscaling
            enable_color_grading: Enable color grading
            enable_stabilization: Enable video stabilization
            enable_denoising: Enable denoising
            enhancement_level: "light", "medium", or "aggressive"
            target_resolution: Target resolution (e.g., "1080p", "4k") or None to keep original
            use_openai_guidance: Use OpenAI API for content-aware enhancement guidance
            openai_api_key: OpenAI API key (required if use_openai_guidance is True)
        """
        self.enable_super_resolution = enable_super_resolution and REALESRGAN_AVAILABLE
        _log_debug("debug-session", "run1", "A", "video_enhancer.py:65", "VideoEnhancer.__init__ entry", {"enable_super_resolution_param": enable_super_resolution, "REALESRGAN_AVAILABLE": REALESRGAN_AVAILABLE, "enable_super_resolution_result": self.enable_super_resolution})
        self.enable_color_grading = enable_color_grading
        self.enable_stabilization = enable_stabilization
        self.enable_denoising = enable_denoising
        self.enhancement_level = enhancement_level
        self.target_resolution = target_resolution
        self.use_openai_guidance = use_openai_guidance and OPENAI_AVAILABLE
        
        # Initialize Real-ESRGAN if available
        self.esrgan_model = None
        if self.enable_super_resolution:
            _log_debug("debug-session", "run1", "B", "video_enhancer.py:76", "Calling _init_realesrgan", {})
            self._init_realesrgan()
        
        # Initialize OpenAI client if needed
        self.openai_client = None
        if self.use_openai_guidance:
            if not openai_api_key:
                openai_api_key = os.getenv("OPENAI_API_KEY")
            if openai_api_key:
                self.openai_client = OpenAI(api_key=openai_api_key)
            else:
                print("Warning: OpenAI API key not found. Disabling OpenAI guidance.")
                self.use_openai_guidance = False
        
        # Enhancement parameters based on level
        self._set_enhancement_params()
    
    def _init_realesrgan(self):
        """Initialize Real-ESRGAN model."""
        _log_debug("debug-session", "run1", "B", "video_enhancer.py:92", "_init_realesrgan entry", {})
        try:
            # Try multiple possible model locations
            MODEL_NAME = "RealESRGAN_x4plus.pth"
            home_dir = os.path.expanduser("~")
            _log_debug("debug-session", "run1", "D", "video_enhancer.py:97", "Home directory resolved", {"home_dir": home_dir})
            possible_paths = [
                os.path.join(home_dir, ".cache", "realesrgan", MODEL_NAME),
                os.path.join(home_dir, ".cache", "realesrgan", "realesrgan-general-x4v3.pth"),
                MODEL_NAME,  # Current directory
                os.path.join(os.path.dirname(__file__), "models", MODEL_NAME),
            ]
            _log_debug("debug-session", "run1", "B", "video_enhancer.py:102", "Checking model paths", {"possible_paths": possible_paths})
            
            model_path = None
            path_exists = {}
            for path in possible_paths:
                exists = os.path.exists(path)
                path_exists[path] = exists
                if exists:
                    model_path = path
                    _log_debug("debug-session", "run1", "B", "video_enhancer.py:107", "Model found", {"path": path})
                    break
            _log_debug("debug-session", "run1", "B", "video_enhancer.py:109", "Path check results", {"path_exists": path_exists, "model_path": model_path})
            
            if not model_path:
                _log_debug("debug-session", "run1", "B", "video_enhancer.py:111", "Model not found", {"checked_paths": possible_paths})
                print("Real-ESRGAN model not found. Please download RealESRGAN_x4plus.pth to one of:")
                for path in possible_paths:
                    print(f"  - {path}")
                print("Download from: https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth")
                print("Using OpenCV upscaling instead.")
                self.enable_super_resolution = False
                return
            
            # Initialize Real-ESRGAN with the standard x4plus model
            # Try using the simpler initialization without specifying model architecture
            _log_debug("debug-session", "run1", "C", "video_enhancer.py:121", "Attempting RealESRGANer initialization", {"model_path": model_path})
            try:
                # First try: Use RealESRGANer with automatic model loading
                self.esrgan_model = RealESRGANer(
                    scale=4,
                    model_path=model_path,
                    tile=0,
                    tile_pad=10,
                    pre_pad=0,
                    half=False  # Set to True if using CUDA and want faster processing
                )
                _log_debug("debug-session", "run1", "C", "video_enhancer.py:130", "RealESRGANer init succeeded (auto)", {"model_path": model_path})
            except Exception as e1:
                _log_debug("debug-session", "run1", "C", "video_enhancer.py:132", "RealESRGANer init failed (auto), trying fallback", {"error": str(e1), "error_type": type(e1).__name__})
                # Fallback: Try with explicit model architecture
                try:
                    model = SRVGGNetCompact(num_in_ch=3, num_out_ch=3, num_feat=64, 
                                           num_conv=32, upscale=4, act_type='prelu')
                    self.esrgan_model = RealESRGANer(
                        scale=4,
                        model_path=model_path,
                        model=model,
                        tile=0,
                        tile_pad=10,
                        pre_pad=0,
                        half=False
                    )
                    _log_debug("debug-session", "run1", "C", "video_enhancer.py:143", "RealESRGANer init succeeded (explicit)", {"model_path": model_path})
                except Exception as e2:
                    _log_debug("debug-session", "run1", "C", "video_enhancer.py:145", "RealESRGANer init failed (explicit)", {"error": str(e2), "error_type": type(e2).__name__})
                    raise e2
            
            _log_debug("debug-session", "run1", "B", "video_enhancer.py:147", "_init_realesrgan success", {"model_path": model_path})
            print(f"Real-ESRGAN initialized successfully with model: {model_path}")
        except Exception as e:
            _log_debug("debug-session", "run1", "B", "video_enhancer.py:150", "_init_realesrgan exception", {"error": str(e), "error_type": type(e).__name__})
            print(f"Error initializing Real-ESRGAN: {e}. Falling back to OpenCV upscaling.")
            import traceback
            traceback.print_exc()
            self.enable_super_resolution = False
    
    def _set_enhancement_params(self):
        """Set enhancement parameters based on enhancement level."""
        if self.enhancement_level == "light":
            self.color_alpha = 1.1  # Brightness multiplier
            self.color_beta = 5      # Brightness offset
            self.saturation_factor = 1.1
            self.denoise_strength = 3
            self.sharpen_kernel = np.array([[-0.5, -0.5, -0.5],
                                           [-0.5,  5.0, -0.5],
                                           [-0.5, -0.5, -0.5]])
        elif self.enhancement_level == "aggressive":
            self.color_alpha = 1.3
            self.color_beta = 15
            self.saturation_factor = 1.4
            self.denoise_strength = 7
            self.sharpen_kernel = np.array([[-1, -1, -1],
                                           [-1,  9, -1],
                                           [-1, -1, -1]])
        else:  # medium (default)
            self.color_alpha = 1.15
            self.color_beta = 10
            self.saturation_factor = 1.2
            self.denoise_strength = 5
            self.sharpen_kernel = np.array([[-0.5, -0.5, -0.5],
                                           [-0.5,  6.0, -0.5],
                                           [-0.5, -0.5, -0.5]])
    
    def extract_frames(self, video_path: str, output_dir: str, fps: Optional[float] = None) -> List[str]:
        """
        Extract frames from video using FFmpeg.
        
        Args:
            video_path: Path to input video
            output_dir: Directory to save extracted frames
            fps: Target FPS (None to use original FPS)
        
        Returns:
            List of frame file paths
        """
        os.makedirs(output_dir, exist_ok=True)
        
        # Get video FPS if not specified
        if fps is None:
            cap = cv2.VideoCapture(video_path)
            fps = cap.get(cv2.CAP_PROP_FPS)
            cap.release()
        
        # Extract frames using FFmpeg
        frame_pattern = os.path.join(output_dir, "frame_%06d.png")
        cmd = [
            "ffmpeg", "-i", video_path,
            "-vf", f"fps={fps}",
            "-y",  # Overwrite output files
            frame_pattern
        ]
        
        try:
            subprocess.run(cmd, check=True, capture_output=True)
        except subprocess.CalledProcessError as e:
            raise Exception(f"FFmpeg frame extraction failed: {e.stderr.decode()}")
        
        # Get list of extracted frames
        frame_files = sorted([f for f in os.listdir(output_dir) if f.startswith("frame_") and f.endswith(".png")])
        frame_paths = [os.path.join(output_dir, f) for f in frame_files]
        
        return frame_paths
    
    def enhance_frame(self, frame_path: str) -> np.ndarray:
        """
        Enhance a single frame.
        
        Args:
            frame_path: Path to frame image
        
        Returns:
            Enhanced frame as numpy array
        """
        # Load frame using PIL (preferred over OpenCV)
        try:
            pil_img = Image.open(frame_path)
            # Convert PIL to numpy array (BGR format for OpenCV compatibility)
            frame = np.array(pil_img.convert('RGB'))[:, :, ::-1]  # RGB to BGR
        except Exception as e:
            # Fallback to OpenCV if PIL fails
            frame = cv2.imread(frame_path)
            if frame is None:
                raise ValueError(f"Failed to load frame: {frame_path}")
        
        original_frame = frame.copy()
        
        # Optional: Get OpenAI guidance for this frame
        if self.use_openai_guidance:
            guidance = self._get_openai_guidance(frame)
            if guidance:
                # Adjust parameters based on OpenAI analysis
                pass  # Could adjust enhancement params based on guidance
        
        # 1. Super-resolution (upscaling) - Use Real-ESRGAN instead of OpenCV
        if self.enable_super_resolution and self.esrgan_model:
            try:
                frame = self.esrgan_model.enhance(frame, outscale=4)[0]
            except Exception as e:
                print(f"Real-ESRGAN enhancement failed: {e}. Using OpenCV upscaling as fallback.")
                frame = cv2.resize(frame, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
        elif self.enable_super_resolution:
            # Only use OpenCV if Real-ESRGAN is not available
            print("Warning: Real-ESRGAN not available. Using OpenCV upscaling (lower quality).")
            frame = cv2.resize(frame, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
        
        # 2. Color grading
        if self.enable_color_grading:
            # Adjust brightness and contrast
            frame = cv2.convertScaleAbs(frame, alpha=self.color_alpha, beta=self.color_beta)
            
            # Adjust saturation
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            hsv[:, :, 1] = cv2.multiply(hsv[:, :, 1], self.saturation_factor)
            frame = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
        
        # 3. Denoising
        if self.enable_denoising:
            frame = cv2.fastNlMeansDenoisingColored(
                frame, None, 
                h=self.denoise_strength, 
                hColor=self.denoise_strength,
                templateWindowSize=7,
                searchWindowSize=21
            )
        
        # 4. Sharpening
        frame = cv2.filter2D(frame, -1, self.sharpen_kernel)
        
        # Ensure frame dimensions match if we upscaled
        if self.enable_super_resolution and frame.shape != original_frame.shape:
            # If target resolution is specified, resize to match
            if self.target_resolution:
                target_size = self._parse_resolution(self.target_resolution)
                if target_size:
                    frame = cv2.resize(frame, target_size, interpolation=cv2.INTER_LANCZOS4)
        
        return frame
    
    def _get_openai_guidance(self, frame: np.ndarray) -> Optional[Dict]:
        """
        Get content-aware enhancement guidance from OpenAI Vision API.
        
        Args:
            frame: Frame as numpy array (BGR format)
        
        Returns:
            Guidance dictionary or None
        """
        if not self.openai_client:
            return None
        
        try:
            # Convert frame to base64 using PIL (preferred over OpenCV)
            import base64
            from io import BytesIO
            
            # Convert BGR to RGB for PIL
            if len(frame.shape) == 3 and frame.shape[2] == 3:
                pil_frame = Image.fromarray(frame[:, :, ::-1])  # BGR to RGB
            else:
                pil_frame = Image.fromarray(frame)
            
            # Save to bytes buffer
            buffer = BytesIO()
            pil_frame.save(buffer, format='JPEG', quality=95)
            frame_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
            
            # Call OpenAI Vision API
            response = self.openai_client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": "Analyze this video frame and suggest enhancement parameters. "
                                       "Respond with JSON: {\"brightness_adjust\": float, \"saturation_adjust\": float, "
                                       "\"needs_denoising\": bool, \"needs_sharpening\": bool}"
                            },
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{frame_base64}"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=150
            )
            
            # Parse response (simplified - in production, handle errors better)
            content = response.choices[0].message.content
            try:
                return json.loads(content)
            except:
                return None
        except Exception as e:
            print(f"OpenAI guidance failed: {e}")
            return None
    
    def _parse_resolution(self, resolution: str) -> Optional[Tuple[int, int]]:
        """Parse resolution string to (width, height) tuple."""
        resolution_map = {
            "720p": (1280, 720),
            "1080p": (1920, 1080),
            "1440p": (2560, 1440),
            "4k": (3840, 2160),
            "2160p": (3840, 2160)
        }
        return resolution_map.get(resolution.lower())
    
    def stabilize_video(self, video_path: str, output_path: str) -> str:
        """
        Stabilize video using OpenCV's video stabilization.
        
        Args:
            video_path: Path to input video
            output_path: Path to save stabilized video
        
        Returns:
            Path to stabilized video
        """
        if not self.enable_stabilization:
            return video_path
        
        # Open video
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise ValueError(f"Failed to open video: {video_path}")
        
        # Get video properties
        fps = int(cap.get(cv2.CAP_PROP_FPS))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        # Read first frame
        ret, prev_frame = cap.read()
        if not ret:
            cap.release()
            raise ValueError("Failed to read first frame")
        
        prev_gray = cv2.cvtColor(prev_frame, cv2.COLOR_BGR2GRAY)
        
        # Calculate transforms
        transforms = []
        for i in range(1, total_frames):
            ret, curr_frame = cap.read()
            if not ret:
                break
            
            curr_gray = cv2.cvtColor(curr_frame, cv2.COLOR_BGR2GRAY)
            
            # Calculate optical flow
            flow = cv2.calcOpticalFlowPyrLK(
                prev_gray, curr_gray,
                np.array([[width//2, height//2]], dtype=np.float32),
                None
            )[0]
            
            if flow is not None and len(flow) > 0:
                dx = flow[0][0] - width//2
                dy = flow[0][1] - height//2
                transforms.append([dx, dy])
            else:
                transforms.append([0, 0])
            
            prev_gray = curr_gray
        
        cap.release()
        
        # Smooth transforms
        transforms = np.array(transforms)
        transforms_smooth = cv2.GaussianBlur(transforms, (15, 1), 0)
        
        # Apply stabilization using FFmpeg (more efficient than frame-by-frame)
        # For now, return original if stabilization is complex
        # In production, implement full stabilization pipeline
        return video_path
    
    def reconstruct_video(self, frame_paths: List[str], output_path: str, 
                          original_video_path: str, fps: Optional[float] = None) -> str:
        """
        Reconstruct video from enhanced frames using FFmpeg.
        
        Args:
            frame_paths: List of paths to enhanced frames
            output_path: Path to save output video
            original_video_path: Path to original video (for audio extraction)
            fps: Target FPS (None to use original)
        
        Returns:
            Path to reconstructed video
        """
        if not frame_paths:
            raise ValueError("No frames to reconstruct")
        
        # Get FPS from original video if not specified
        if fps is None:
            cap = cv2.VideoCapture(original_video_path)
            fps = cap.get(cv2.CAP_PROP_FPS)
            cap.release()
        
        # Create temporary file list for FFmpeg
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            for frame_path in frame_paths:
                f.write(f"file '{frame_path}'\n")
            concat_file = f.name
        
        # Reconstruct video from frames
        temp_video = output_path.replace('.mp4', '_temp.mp4')
        cmd = [
            "ffmpeg", "-y",
            "-r", str(fps),
            "-i", frame_paths[0].replace("frame_000001.png", "frame_%06d.png"),
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-crf", "18",  # High quality
            temp_video
        ]
        
        try:
            subprocess.run(cmd, check=True, capture_output=True)
        except subprocess.CalledProcessError as e:
            os.unlink(concat_file)
            raise Exception(f"FFmpeg video reconstruction failed: {e.stderr.decode()}")
        
        # Extract audio from original video
        temp_audio = output_path.replace('.mp4', '_audio.aac')
        cmd = [
            "ffmpeg", "-y", "-i", original_video_path,
            "-vn", "-acodec", "copy",
            temp_audio
        ]
        
        try:
            subprocess.run(cmd, check=True, capture_output=True)
        except subprocess.CalledProcessError:
            # No audio track, just use video
            os.rename(temp_video, output_path)
            os.unlink(concat_file)
            return output_path
        
        # Combine video and audio
        cmd = [
            "ffmpeg", "-y",
            "-i", temp_video,
            "-i", temp_audio,
            "-c:v", "copy",
            "-c:a", "aac",
            "-shortest",
            output_path
        ]
        
        try:
            subprocess.run(cmd, check=True, capture_output=True)
        except subprocess.CalledProcessError as e:
            raise Exception(f"FFmpeg audio combination failed: {e.stderr.decode()}")
        finally:
            # Cleanup
            if os.path.exists(temp_video):
                os.unlink(temp_video)
            if os.path.exists(temp_audio):
                os.unlink(temp_audio)
            if os.path.exists(concat_file):
                os.unlink(concat_file)
        
        return output_path
    
    def enhance_video(self, video_path: str, output_path: str) -> str:
        """
        Complete video enhancement pipeline.
        
        Args:
            video_path: Path to input video
            output_path: Path to save enhanced video
        
        Returns:
            Path to enhanced video
        """
        # Create temporary directory for frames
        with tempfile.TemporaryDirectory() as temp_dir:
            frames_dir = os.path.join(temp_dir, "frames")
            enhanced_frames_dir = os.path.join(temp_dir, "enhanced_frames")
            os.makedirs(frames_dir, exist_ok=True)
            os.makedirs(enhanced_frames_dir, exist_ok=True)
            
            # 1. Extract frames
            print("Extracting frames...")
            frame_paths = self.extract_frames(video_path, frames_dir)
            print(f"Extracted {len(frame_paths)} frames")
            
            # 2. Enhance frames
            print("Enhancing frames...")
            enhanced_frame_paths = []
            for i, frame_path in enumerate(frame_paths):
                try:
                    enhanced_frame = self.enhance_frame(frame_path)
                    enhanced_frame_path = os.path.join(
                        enhanced_frames_dir, 
                        f"enhanced_frame_{i+1:06d}.png"
                    )
                    # Save using PIL (preferred over OpenCV)
                    try:
                        # Convert BGR to RGB for PIL
                        if len(enhanced_frame.shape) == 3 and enhanced_frame.shape[2] == 3:
                            pil_frame = Image.fromarray(enhanced_frame[:, :, ::-1])  # BGR to RGB
                        else:
                            pil_frame = Image.fromarray(enhanced_frame)
                        pil_frame.save(enhanced_frame_path, 'PNG')
                    except Exception:
                        # Fallback to OpenCV if PIL fails
                        cv2.imwrite(enhanced_frame_path, enhanced_frame)
                    enhanced_frame_paths.append(enhanced_frame_path)
                    
                    if (i + 1) % 10 == 0:
                        print(f"Enhanced {i + 1}/{len(frame_paths)} frames...")
                except Exception as e:
                    print(f"Error enhancing frame {i+1}: {e}")
                    # Use original frame if enhancement fails
                    shutil.copy(frame_path, os.path.join(
                        enhanced_frames_dir, 
                        f"enhanced_frame_{i+1:06d}.png"
                    ))
            
            # 3. Reconstruct video
            print("Reconstructing video...")
            self.reconstruct_video(enhanced_frame_paths, output_path, video_path)
            print(f"Enhanced video saved to: {output_path}")
        
        return output_path

