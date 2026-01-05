"""
Video processing module for scene detection, clip extraction, and *editor-friendly* metadata.

RECOMMENDED WORKFLOW (implemented here):
- Scene boundary detection (PySceneDetect if available; fallback = uniform slicing)
- For each clip:
    1) Extract clip (ffmpeg)
    2) Extract representative frames:
         - scene-change keyframes (ffmpeg scene filter)
         - + low-rate sampling fallback (1 fps) capped
    3) Optional: audio transcript (ffmpeg -> wav + OpenAI transcription if available)
    4) Use a multimodal LLM on frames (+ transcript) to produce:
         - short_description (for editor bin)
         - objects list
         - activities list
         - setting
         - quality_notes
         - best_moments (optional)
    5) Generate thumbnail (midpoint)
    6) Save to database

LLM PROVIDER SWITCH:
    Set LLM_PROVIDER environment variable to "openai" or "gemini" to manually select:
    - "openai": Uses OpenAI GPT-4 Vision models (default if OPENAI_API_KEY is set)
    - "gemini": Uses Google Gemini models (requires GEMINI_API_KEY)
    
    Example: export LLM_PROVIDER=gemini

This module maintains the SAME process_video(file_path, user_id, video_id) interface.
"""

from __future__ import annotations

from pathlib import Path
import uuid
import subprocess
import json
import os
import re
import base64
from typing import List, Dict, Optional, Any, Tuple
from collections import Counter

from shared.db import save_video_clip

# -------------------------------
# Optional deps (graceful)
# -------------------------------
try:
    from scenedetect import open_video, SceneManager
    from scenedetect.detectors import ContentDetector
    SCENEDETECT_AVAILABLE = True
except Exception:
    SCENEDETECT_AVAILABLE = False
    print("Warning: scenedetect not available. Scene detection will use fallback.")

try:
    import openai  # OpenAI Python SDK
    OPENAI_AVAILABLE = True
    print("OpenAI available")
except Exception:
    OPENAI_AVAILABLE = False
    print("Warning: openai not available. LLM metadata generation will use fallback.")

try:
    import google.generativeai as genai
    from PIL import Image
    GEMINI_AVAILABLE = True
    print("Gemini (google-generativeai) available")
except Exception:
    GEMINI_AVAILABLE = False
    print("Warning: google-generativeai not available. Gemini LLM metadata generation will use fallback.")

# -------------------------------
# Tunables
# -------------------------------
DEFAULT_UNIFORM_WINDOW_SECONDS = 4

# Frame extraction knobs
KEYFRAME_SCENE_THRESHOLD = 0.30       # ffmpeg "scene" threshold (0..1), higher = fewer keyframes
MAX_KEYFRAMES_PER_CLIP = 8            # cap keyframes to avoid huge prompts
FALLBACK_FPS = 1                      # fallback sampling rate
MAX_FALLBACK_FRAMES_PER_CLIP = 6      # cap fallback sampled frames

# Scene detection knobs
SCENE_DETECT_THRESHOLD = float(os.getenv("SCENE_DETECT_THRESHOLD", "27.0"))  # ContentDetector threshold
SCENE_DETECT_MIN_LEN = int(os.getenv("SCENE_DETECT_MIN_LEN", "15"))  # Minimum scene length in frames
SCENE_TRIM_FRAMES = int(os.getenv("SCENE_TRIM_FRAMES", "5"))  # Frames to trim on each side of boundary

# LLM Provider Switch
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "").lower()
if not LLM_PROVIDER:
    if os.getenv("OPENAI_API_KEY"):
        LLM_PROVIDER = "openai"
    elif os.getenv("GEMINI_API_KEY"):
        LLM_PROVIDER = "gemini"
    else:
        LLM_PROVIDER = "openai"  # Default fallback

# LLM knobs
OPENAI_VISION_MODEL = os.getenv("OPENAI_VISION_MODEL", "gpt-4o-mini")
OPENAI_TRANSCRIBE_MODEL = os.getenv("OPENAI_TRANSCRIBE_MODEL", "whisper-1")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3-flash-preview")
GEMINI_MAX_OUTPUT_TOKENS = int(os.getenv("GEMINI_MAX_OUTPUT_TOKENS", "8192"))  # High default to avoid truncation
ENABLE_TRANSCRIPTION = os.getenv("ENABLE_TRANSCRIPTION", "false").lower() in ("1", "true", "yes")
TRANSCRIBE_MAX_SECONDS = int(os.getenv("TRANSCRIBE_MAX_SECONDS", "45"))


# -------------------------------
# Public API
# -------------------------------
def process_video(file_path: str, user_id: str, video_id: str) -> List[Dict]:
    """
    Process a video file and extract clips with metadata.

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
    frames_root_dir = Path("tmp/frames")
    frames_root_dir.mkdir(parents=True, exist_ok=True)
    audio_root_dir = Path("tmp/audio")
    audio_root_dir.mkdir(parents=True, exist_ok=True)

    # Step 1: Detect scenes
    print("Detecting scenes")
    scenes = detect_scenes(file_path)
    print("Scenes detected:", len(scenes))

    # Step 2: Fallback to uniform clips if no scenes detected
    if not scenes:
        print("No scenes detected, using uniform time slicing")
        scenes = create_uniform_clips(file_path, window_seconds=DEFAULT_UNIFORM_WINDOW_SECONDS)

    print(f"Found {len(scenes)} clips to process")

    processed_clips: List[Dict[str, Any]] = []

    for i, scene in enumerate(scenes):
        start_ms = int(scene["start_ms"])
        end_ms = int(scene["end_ms"])

        print(f"\nProcessing clip {i+1}/{len(scenes)}: {start_ms}ms - {end_ms}ms")

        try:
            clip_id = str(uuid.uuid4())
            clip_filename = f"{clip_id}.mp4"
            clip_path = clips_dir / clip_filename

            # Extract clip
            extract_clip(file_path, start_ms, end_ms, str(clip_path))

            # Extract representative frames
            clip_frames_dir = frames_root_dir / clip_id
            clip_frames_dir.mkdir(parents=True, exist_ok=True)

            frame_paths = extract_representative_frames(
                video_path=str(clip_path),
                output_dir=str(clip_frames_dir),
                scene_threshold=KEYFRAME_SCENE_THRESHOLD,
                max_keyframes=MAX_KEYFRAMES_PER_CLIP,
                fallback_fps=FALLBACK_FPS,
                max_fallback_frames=MAX_FALLBACK_FRAMES_PER_CLIP,
            )

            # Optional: transcribe audio (bounded)
            transcript: Optional[str] = None
            if ENABLE_TRANSCRIPTION:
                clip_duration_s = max(0.0, (end_ms - start_ms) / 1000.0)
                if clip_duration_s <= TRANSCRIBE_MAX_SECONDS:
                    transcript = transcribe_clip_audio(
                        video_path=str(clip_path),
                        audio_dir=str(audio_root_dir),
                        clip_id=clip_id,
                    )
                else:
                    transcript = None

            # Generate metadata using LLM (frames + optional transcript)
            meta = generate_clip_metadata(frame_paths=frame_paths, transcript=transcript)
            print(f"Metadata generated: {meta}")
            # Generate thumbnail (midpoint in source video timeline)
            thumbnail_timestamp_ms = (start_ms + end_ms) // 2
            thumbnail_filename = f"{clip_id}.jpg"
            thumbnail_path = thumbnails_dir / thumbnail_filename
            thumbnail_result = generate_thumbnail(
                file_path,
                thumbnail_timestamp_ms,
                str(thumbnail_path),
            )

            # Build clip_data (maintaining existing schema)
            objects = meta.get("objects", [])
            description = meta.get("short_description") or meta.get("description") or fallback_description(objects)

            clip_data = {
                "clip_id": clip_id,
                "video_id": video_id,
                "user_id": user_id,
                "storage_path": str(clip_path.absolute()),
                "start_time_ms": start_ms,
                "end_time_ms": end_ms,

                # Keep prior fields
                "objects": objects,
                "actions": meta.get("activities", []) or [],
                "scenes": meta.get("scenes", []) or [],
                "audio_tags": meta.get("audio_tags", []) or [],

                "description": description,
                "thumbnail_path": str(thumbnail_path.absolute()) if thumbnail_result else None,

                # Extra helpful editor metadata (won't break old consumers if ignored)
                "setting": meta.get("setting"),
                "quality_notes": meta.get("quality_notes", []),
                "best_moments": meta.get("best_moments", []),
                "transcript": transcript,
                "frame_paths": [str(Path(p).absolute()) for p in frame_paths],
            }

            save_video_clip(clip_data)
            processed_clips.append(clip_data)

            print(f"Saved clip {clip_id} | objects={objects} | desc={description}")

        except Exception as e:
            print(f"Error processing clip {i+1}: {e}")
            import traceback
            traceback.print_exc()
            continue

    print(f"\nSuccessfully processed {len(processed_clips)} clips from {file_path}")
    return processed_clips


# -------------------------------
# Scene detection / slicing
# -------------------------------
def detect_scenes(video_path: str) -> List[Dict]:
    """
    Detect scene boundaries in a video using PySceneDetect with ContentDetector.
    Trims frames on each side of boundaries to avoid ugly transitions.

    Returns list of scene dictionaries with start_ms and end_ms.
    """
    if not SCENEDETECT_AVAILABLE:
        return []

    try:
        video = open_video(video_path)
        scene_manager = SceneManager()
        scene_manager.add_detector(
            ContentDetector(threshold=SCENE_DETECT_THRESHOLD, min_scene_len=SCENE_DETECT_MIN_LEN)
        )
        scene_manager.detect_scenes(video)
        scene_list = scene_manager.get_scene_list()

        if not scene_list:
            return []

        fps = video.frame_rate
        k = SCENE_TRIM_FRAMES  # Frames to trim on each side of boundary

        # Trim scenes to avoid transition buffers
        trimmed_scenes: List[Tuple[int, int]] = []
        for i, (start_time, end_time) in enumerate(scene_list):
            s = start_time.get_frames()
            e = end_time.get_frames()

            # Trim start if it's not the first scene
            if i > 0:
                s += k

            # Trim end if it's not the last scene
            if i < len(scene_list) - 1:
                e -= k

            if e > s:
                trimmed_scenes.append((s, e))

        # Convert frame numbers to milliseconds
        scenes: List[Dict[str, int]] = []
        for (start_frames, end_frames) in trimmed_scenes:
            start_ms = int((start_frames / fps) * 1000)
            end_ms = int((end_frames / fps) * 1000)
            if end_ms > start_ms:
                scenes.append({"start_ms": start_ms, "end_ms": end_ms})

        return scenes

    except Exception as e:
        print(f"Error detecting scenes: {e}")
        import traceback
        traceback.print_exc()
        return []


def create_uniform_clips(video_path: str, window_seconds: int = 4) -> List[Dict]:
    """
    Create uniform time-sliced clips as fallback when scene detection fails.
    """
    try:
        duration_ms = int(get_video_duration_seconds(video_path) * 1000)
        if duration_ms <= 0:
            return [{"start_ms": 0, "end_ms": 10_000}]

        window_ms = max(500, window_seconds * 1000)
        clips: List[Dict[str, int]] = []
        start_ms = 0
        while start_ms < duration_ms:
            end_ms = min(start_ms + window_ms, duration_ms)
            if end_ms > start_ms:
                clips.append({"start_ms": start_ms, "end_ms": end_ms})
            start_ms = end_ms

        return clips

    except Exception as e:
        print(f"Error creating uniform clips: {e}")
        return [{"start_ms": 0, "end_ms": 10_000}]


def get_video_duration_seconds(video_path: str) -> float:
    """
    Get duration using ffprobe.
    """
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", video_path],
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads(result.stdout)
    return float(data.get("format", {}).get("duration", 0.0) or 0.0)


# -------------------------------
# Clip extraction / thumbnails
# -------------------------------
def extract_clip(source_video: str, start_ms: int, end_ms: int, output_path: str) -> str:
    """
    Extract a video clip from source video using ffmpeg (stream copy).
    """
    start_seconds = start_ms / 1000.0
    duration_seconds = max(0.01, (end_ms - start_ms) / 1000.0)

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    try:
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-ss",
                str(start_seconds),
                "-i",
                source_video,
                "-t",
                str(duration_seconds),
                "-c",
                "copy",
                "-y",
                output_path,
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=120,
        )
        if not Path(output_path).exists():
            raise RuntimeError("Clip extraction completed but output file not found.")
        return output_path

    except subprocess.TimeoutExpired:
        raise RuntimeError("Clip extraction timed out.")
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"Clip extraction failed: {e.stderr}")
    except FileNotFoundError:
        raise RuntimeError("ffmpeg not found. Please install ffmpeg.")


def generate_thumbnail(video_path: str, timestamp_ms: int, output_path: str) -> Optional[str]:
    """
    Generate a thumbnail from a video at a specific timestamp.
    """
    timestamp_seconds = timestamp_ms / 1000.0
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    try:
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-ss",
                str(timestamp_seconds),
                "-i",
                video_path,
                "-vframes",
                "1",
                "-y",
                output_path,
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=60,
        )

        return output_path if Path(output_path).exists() else None

    except Exception as e:
        print(f"Error generating thumbnail: {e}")
        return None


# -------------------------------
# Representative frame extraction
# -------------------------------
def extract_representative_frames(
    video_path: str,
    output_dir: str,
    scene_threshold: float,
    max_keyframes: int,
    fallback_fps: int,
    max_fallback_frames: int,
) -> List[str]:
    """
    Extract keyframes (scene-change) + fallback sampled frames (1 fps) from a clip.

    Returns:
        List[str] of image paths (JPEG) in output_dir, sorted.
    """
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    key_dir = out_dir / "keyframes"
    fb_dir = out_dir / "sampled"
    key_dir.mkdir(parents=True, exist_ok=True)
    fb_dir.mkdir(parents=True, exist_ok=True)

    keyframes = _ffmpeg_extract_scene_keyframes(
        video_path=video_path,
        output_dir=str(key_dir),
        scene_threshold=scene_threshold,
        max_frames=max_keyframes,
    )

    sampled = _ffmpeg_extract_fps_frames(
        video_path=video_path,
        output_dir=str(fb_dir),
        fps=fallback_fps,
        max_frames=max_fallback_frames,
    )

    # Prefer keyframes; if too few, top up with sampled frames
    chosen: List[str] = []
    chosen.extend(keyframes)

    # top-up (avoid duplicates by basename)
    existing = set(Path(p).name for p in chosen)
    for p in sampled:
        if Path(p).name not in existing:
            chosen.append(p)
            existing.add(Path(p).name)
        if len(chosen) >= max_keyframes + max_fallback_frames:
            break

    # If still nothing, fallback to thumbnail-like first frame
    if not chosen:
        single = _ffmpeg_extract_single_frame(video_path=video_path, output_path=str(out_dir / "frame_000.jpg"))
        if single:
            chosen = [single]

    chosen = sorted(chosen)
    return chosen


def _ffmpeg_extract_scene_keyframes(
    video_path: str,
    output_dir: str,
    scene_threshold: float,
    max_frames: int,
) -> List[str]:
    """
    Uses ffmpeg scene-change detection filter: select='gt(scene,THRESH)'.

    Note: This requires ffmpeg built-in scene detection support (common builds).
    """
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pattern = str(out_dir / "kf_%03d.jpg")

    try:
        # scene filter; scale to keep prompts lighter
        vf = f"select='gt(scene,{scene_threshold})',scale=768:-1"
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                video_path,
                "-vf",
                vf,
                "-vsync",
                "vfr",
                "-q:v",
                "3",
                "-frames:v",
                str(max_frames),
                "-y",
                pattern,
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=90,
        )
    except Exception:
        # Not fatal; caller will fallback to sampling
        return []

    frames = sorted(str(p) for p in out_dir.glob("kf_*.jpg"))
    return frames[:max_frames]


def _ffmpeg_extract_fps_frames(
    video_path: str,
    output_dir: str,
    fps: int,
    max_frames: int,
) -> List[str]:
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pattern = str(out_dir / "s_%03d.jpg")

    try:
        vf = f"fps={max(1, int(fps))},scale=768:-1"
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                video_path,
                "-vf",
                vf,
                "-q:v",
                "4",
                "-frames:v",
                str(max_frames),
                "-y",
                pattern,
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=90,
        )
    except Exception:
        return []

    frames = sorted(str(p) for p in out_dir.glob("s_*.jpg"))
    return frames[:max_frames]


def _ffmpeg_extract_single_frame(video_path: str, output_path: str) -> Optional[str]:
    try:
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                video_path,
                "-vframes",
                "1",
                "-q:v",
                "3",
                "-y",
                output_path,
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )
        return output_path if Path(output_path).exists() else None
    except Exception:
        return None


# -------------------------------
# Optional transcription
# -------------------------------
def transcribe_clip_audio(video_path: str, audio_dir: str, clip_id: str) -> Optional[str]:
    """
    Extract audio to wav and transcribe using the configured LLM provider.
    
    Note: Currently only OpenAI supports audio transcription. If using Gemini,
    transcription will fall back to OpenAI if available, or be skipped.
    """
    # Gemini doesn't have a direct audio transcription API like OpenAI Whisper
    # For now, we'll use OpenAI for transcription regardless of LLM_PROVIDER setting
    # This can be enhanced later if Gemini adds audio transcription support
    
    if not OPENAI_AVAILABLE:
        print("OpenAI not available; skipping transcription.")
        return None

    if not os.getenv("OPENAI_API_KEY"):
        print("OPENAI_API_KEY not set; skipping transcription.")
        return None

    out_dir = Path(audio_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    wav_path = out_dir / f"{clip_id}.wav"

    try:
        # Extract mono 16k wav for transcription
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                video_path,
                "-ac",
                "1",
                "-ar",
                "16000",
                "-vn",
                "-y",
                str(wav_path),
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=60,
        )
    except Exception as e:
        print(f"Audio extract failed: {e}")
        return None

    if not wav_path.exists():
        return None

    try:
        client = openai.OpenAI()
        with open(wav_path, "rb") as f:
            # The exact method name depends on your openai SDK version.
            # Most recent SDKs support audio transcriptions via client.audio.transcriptions.create(...)
            resp = client.audio.transcriptions.create(
                model=OPENAI_TRANSCRIBE_MODEL,
                file=f,
            )
        # resp can be dict-like or an object with .text
        text = getattr(resp, "text", None) or (resp.get("text") if isinstance(resp, dict) else None)
        if text:
            return text.strip()
        return None

    except Exception as e:
        print(f"Transcription failed: {e}")
        return None


# -------------------------------
# LLM metadata generation (frames + optional transcript)
# -------------------------------
def generate_clip_metadata(frame_paths: List[str], transcript: Optional[str]) -> Dict[str, Any]:
    """
    Generate short_description + objects + activities, suitable for editor bins.

    Output shape (best effort):
    {
      "short_description": str,
      "objects": [str],
      "activities": [str],
      "setting": str | null,
      "quality_notes": [str],
      "best_moments": [{"t_start": float, "t_end": float, "note": str}]
    }
    """
    # Determine which provider to use based on LLM_PROVIDER setting
    use_gemini = (LLM_PROVIDER == "gemini" and GEMINI_AVAILABLE and os.getenv("GEMINI_API_KEY"))
    use_openai = (LLM_PROVIDER == "openai" and OPENAI_AVAILABLE and os.getenv("OPENAI_API_KEY"))
    
    # Fallback: try the other provider if preferred one isn't available
    if not use_gemini and not use_openai:
        # Try to use available provider as fallback
        if GEMINI_AVAILABLE and os.getenv("GEMINI_API_KEY"):
            use_gemini = True
            print(f"LLM_PROVIDER={LLM_PROVIDER} not available, falling back to Gemini")
        elif OPENAI_AVAILABLE and os.getenv("OPENAI_API_KEY"):
            use_openai = True
            print(f"LLM_PROVIDER={LLM_PROVIDER} not available, falling back to OpenAI")
        else:
            print(f"No LLM provider available (LLM_PROVIDER={LLM_PROVIDER})")
            return fallback_metadata_from_filenames(frame_paths)

    # Keep prompts cheap and stable
    prompt = _build_metadata_prompt(transcript=transcript)
    use_frames = frame_paths[: (MAX_KEYFRAMES_PER_CLIP + MAX_FALLBACK_FRAMES_PER_CLIP)]
    
    try:
        if use_gemini:
            print(f"Using Gemini model (Python SDK): {GEMINI_MODEL}")
            gemini_api_key = os.getenv("GEMINI_API_KEY")
            gemini_model = GEMINI_MODEL

            # If images missing, fallback early
            if not use_frames:
                print("Warning: No valid images found for Gemini analysis")
                return fallback_metadata_from_filenames(frame_paths)
            
            # Configure Gemini API
            print(f"Configuring Gemini API with key: {gemini_api_key}")
            genai.configure(api_key=gemini_api_key)
            model = genai.GenerativeModel(gemini_model)
            
            # Prepare content parts: text prompt + images
            content_parts = [prompt]
            print(f"Use frames: {use_frames}")
            print(f"Content parts: {content_parts}")
            
            for img_path in use_frames:
                try:
                    img = Image.open(img_path)
                    content_parts.append(img)
                except Exception as e:
                    print(f"Warning: Could not load image {img_path}: {e}")
                    continue
            
            if len(content_parts) == 1:  # Only prompt, no images
                print("Warning: No valid images loaded for Gemini analysis")
                return fallback_metadata_from_filenames(frame_paths)
            
            # Generate content
            response = model.generate_content(
                content_parts,
                generation_config={
                    "temperature": 0.2,
                    "max_output_tokens": GEMINI_MAX_OUTPUT_TOKENS,
                }
            )

            print(f"Gemini response: {response}")
            
            # Check for truncation and other finish reasons
            finish_reason = None
            if hasattr(response, 'candidates') and response.candidates:
                finish_reason = response.candidates[0].finish_reason
                print(f"Gemini finish_reason: {finish_reason}")
                
                # Finish reason codes: 1=STOP (normal), 2=MAX_TOKENS (truncated), 3=SAFETY (blocked), 4=RECITATION (blocked)
                if finish_reason == 2:  # MAX_TOKENS
                    print(f"Warning: Response truncated due to max_output_tokens limit ({GEMINI_MAX_OUTPUT_TOKENS})")
                    print("Consider increasing GEMINI_MAX_OUTPUT_TOKENS environment variable if this persists")
                elif finish_reason == 3:  # SAFETY
                    print("Warning: Response blocked due to safety filters")
                    return fallback_metadata_from_filenames(frame_paths)
                elif finish_reason == 4:  # RECITATION
                    print("Warning: Response blocked due to recitation policy")
                    return fallback_metadata_from_filenames(frame_paths)
            
            # Extract text from response
            text = response.text if hasattr(response, 'text') else str(response)
            if not text:
                raise ValueError("Empty response from Gemini API")
            
            # Log the raw text for debugging (first 500 chars)
            print(f"Gemini response text (first 500 chars): {text[:500]}")
            
            meta = _safe_parse_json(text)
            
            # If JSON parsing failed or returned empty, check if it's due to truncation
            if not meta or not meta.get("short_description"):
                if finish_reason == 2:
                    print(f"Error: JSON incomplete due to token limit. Response was truncated.")
                    print(f"Raw response text: {text}")
                elif finish_reason:
                    print(f"Error: JSON parsing failed with finish_reason={finish_reason}")
                else:
                    print(f"Error: JSON parsing failed or returned empty metadata")
                    print(f"Raw response text: {text[:1000]}")
                return fallback_metadata_from_filenames(frame_paths)
            
            meta = normalize_metadata(meta)
            return meta

        else:
            # Use OpenAI
            print(f"Using OpenAI model: {OPENAI_VISION_MODEL}")
            messages_content: List[Dict[str, Any]] = [{"type": "text", "text": prompt}]
            for p in use_frames:
                try:
                    img_bytes = Path(p).read_bytes()
                    base64_image = base64.b64encode(img_bytes).decode('utf-8')
                    img_format = "png" if Path(p).suffix.lower() == ".png" else "jpeg"
                    messages_content.append({
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/{img_format};base64,{base64_image}"
                        }
                    })
                except Exception as e:
                    print(f"Warning: Could not encode image {p}: {e}")
                    continue

            client = openai.OpenAI()
            resp = client.chat.completions.create(
                model=OPENAI_VISION_MODEL,
                messages=[
                    {
                        "role": "user",
                        "content": messages_content,
                    }
                ],
                temperature=0.2,
                max_tokens=350,
            )
            text = resp.choices[0].message.content
            if not text:
                raise ValueError("Empty response from OpenAI API")

            meta = _safe_parse_json(text)
            meta = normalize_metadata(meta)
            return meta

    except Exception as e:
        print(f"LLM metadata generation failed ({LLM_PROVIDER}): {e}")
        import traceback
        traceback.print_exc()
        return fallback_metadata_from_filenames(frame_paths)

def _build_metadata_prompt(transcript: Optional[str]) -> str:
    t = (transcript or "").strip()
    transcript_block = f"\nTRANSCRIPT (may be empty):\n{t}\n" if t else "\nTRANSCRIPT: <none>\n"

    return (
        "You are a video logging assistant for an editor.\n"
        "Given several representative frames from ONE short clip, produce STRICT JSON only.\n"
        "Do NOT guess brand names, locations, identities, or specifics you cannot see.\n"
        "Be concise.\n\n"
        "Return JSON with keys:\n"
        "  short_description: string (8-14 words)\n"
        "  objects: array of strings (lowercase, 3-10 items)\n"
        "  activities: array of strings (verbs/gerunds, 0-6 items)\n"
        "  setting: string or null (e.g. 'pasture', 'kitchen', 'office')\n"
        "  quality_notes: array of strings (e.g. 'shaky', 'dark', 'occluded')\n"
        "  best_moments: array (can be empty) of objects {t_start: number, t_end: number, note: string}\n\n"
        "Rules:\n"
        "- Objects must be things visible in frames.\n"
        "- Activities must be inferred only if clearly visible.\n"
        "- If unsure, leave setting null and keep lists short.\n"
        "- best_moments times can be approximate; use seconds within the clip (0..clip_length) if possible; otherwise omit.\n"
        f"{transcript_block}\n"
        "Now analyze the frames and output JSON only."
    )


def _extract_text_from_responses_api(resp: Any) -> str:
    """
    Best-effort extraction across SDK shapes.
    """
    if hasattr(resp, "output_text") and isinstance(resp.output_text, str):
        return resp.output_text

    if hasattr(resp, "output") and isinstance(resp.output, list):
        parts: List[str] = []
        for item in resp.output:
            content = getattr(item, "content", None)
            if isinstance(content, list):
                for c in content:
                    if getattr(c, "type", None) in ("output_text", "text"):
                        parts.append(getattr(c, "text", "") or "")
            if isinstance(item, dict):
                for c in item.get("content", []) or []:
                    if c.get("type") in ("output_text", "text"):
                        parts.append(c.get("text", "") or "")
        return "\n".join(p for p in parts if p).strip()

    if isinstance(resp, dict):
        if isinstance(resp.get("output_text"), str):
            return resp["output_text"]
    return ""


def _safe_parse_json(text: str) -> Dict[str, Any]:
    """
    Parses JSON even if the model wraps it with extra text.
    """
    if not text:
        return {}

    text = text.strip()

    # If it's pure JSON already
    if text.startswith("{") and text.endswith("}"):
        try:
            return json.loads(text)
        except Exception:
            pass

    # Try to locate a JSON object within
    m = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if m:
        candidate = m.group(0)
        try:
            return json.loads(candidate)
        except Exception:
            return {}

    return {}


def normalize_metadata(meta: Dict[str, Any]) -> Dict[str, Any]:
    """
    Normalize keys and types; ensure lists are lists of strings.
    """
    if not isinstance(meta, dict):
        meta = {}

    def _as_str_list(v: Any, max_n: int) -> List[str]:
        if not v:
            return []
        if isinstance(v, str):
            return [v.strip().lower()][:max_n]
        if isinstance(v, list):
            out = []
            for x in v:
                if isinstance(x, str):
                    s = x.strip()
                    if s:
                        out.append(s.lower())
            return out[:max_n]
        return []

    short_desc = meta.get("short_description") or meta.get("description")
    if isinstance(short_desc, str):
        short_desc = short_desc.strip()
    else:
        short_desc = None

    objects = _as_str_list(meta.get("objects"), 10)
    activities = _as_str_list(meta.get("activities"), 6)
    quality_notes = _as_str_list(meta.get("quality_notes"), 8)

    setting = meta.get("setting")
    if isinstance(setting, str):
        setting = setting.strip().lower()
        if not setting:
            setting = None
    else:
        setting = None

    best_moments = meta.get("best_moments")
    if not isinstance(best_moments, list):
        best_moments = []

    cleaned_best: List[Dict[str, Any]] = []
    for bm in best_moments[:6]:
        if not isinstance(bm, dict):
            continue
        note = bm.get("note")
        if not isinstance(note, str) or not note.strip():
            continue
        t_start = bm.get("t_start")
        t_end = bm.get("t_end")
        try:
            t_start = float(t_start)
            t_end = float(t_end)
        except Exception:
            continue
        if t_end <= t_start:
            continue
        cleaned_best.append({"t_start": t_start, "t_end": t_end, "note": note.strip()})

    return {
        "short_description": short_desc,
        "objects": objects,
        "activities": activities,
        "setting": setting,
        "quality_notes": quality_notes,
        "best_moments": cleaned_best,
    }


# -------------------------------
# Fallbacks
# -------------------------------
def fallback_metadata_from_filenames(frame_paths: List[str]) -> Dict[str, Any]:
    """
    Extremely conservative fallback when LLM isn't available.
    
    Args:
        frame_paths: List of frame paths (unused in fallback, kept for interface consistency)
    """
    # frame_paths parameter kept for interface consistency, but not used in fallback
    _ = frame_paths
    return {
        "short_description": "Video clip",
        "objects": [],
        "activities": [],
        "setting": None,
        "quality_notes": [],
        "best_moments": [],
    }


def fallback_description(objects: List[str]) -> str:
    if not objects:
        return "A video clip."
    return f"A clip showing {', '.join(objects[:6])}."


# -------------------------------
# (Optional) legacy helper kept for compatibility with older callers
# -------------------------------
def generate_description(objects: List[str], actions: Optional[List[str]] = None) -> str:
    """
    Legacy function: kept so any existing imports keep working.
    This now simply uses a conservative template.
    """
    if not objects:
        return "A video clip."
    if actions:
        return f"A clip with {', '.join(objects[:6])} where {', '.join(actions[:4])}."
    return f"A clip showing {', '.join(objects[:6])}."


# -------------------------------
# Utilities
# -------------------------------
def _most_common_strings(items: List[str], n: int) -> List[str]:
    c = Counter([x.strip().lower() for x in items if isinstance(x, str) and x.strip()])
    return [k for k, _ in c.most_common(n)]
