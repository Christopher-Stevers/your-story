# Content Sharpening Service

A FastAPI-based microservice for AI-powered video enhancement. This service accepts video uploads and applies various enhancements including super-resolution, color grading, stabilization, and denoising to improve video quality while maintaining realism.

## Overview

The Content Sharpening Service provides asynchronous video processing capabilities through a REST API. Videos are uploaded, processed in the background, and can be downloaded once enhancement is complete.

## Architecture

### How It Works

1. **Upload**: Client uploads a video file via POST `/enhance`
2. **Queue**: Video is saved to `tmp/` directory and a job ID is returned
3. **Process**: Background task processes the video using `VideoEnhancer`
4. **Status**: Client polls `/status/{job_id}` to check progress
5. **Download**: Once complete, client downloads via `/download/{job_id}`

### Components

- **`server.py`**: FastAPI application with REST endpoints
- **`video_enhancer.py`**: Core enhancement engine using Real-ESRGAN (preferred) and OpenCV (fallback), with optional OpenAI guidance
- **Job Status**: In-memory dictionary (in production, use Redis or database)

## Running the Service

### Prerequisites

- Python 3.8+
- FFmpeg installed and in PATH
- (Optional) Real-ESRGAN model for super-resolution (see installation below)
- (Optional) OpenAI API key for content-aware guidance

### Real-ESRGAN Model Installation

To enable high-quality super-resolution (instead of OpenCV upscaling):

1. Download the model:
   ```bash
   # Create directory
   mkdir -p ~/.cache/realesrgan
   
   # Download model (choose one method)
   # Method 1: Using wget
   wget https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth -P ~/.cache/realesrgan/
   
   # Method 2: Using curl
   curl -L https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth -o ~/.cache/realesrgan/RealESRGAN_x4plus.pth
   ```

2. The service will automatically detect and use the model on startup.

**Note**: Without the model, the service will use OpenCV for upscaling (lower quality but still functional).

### Installation

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Set environment variables (optional):
```bash
export OPENAI_API_KEY="your-key-here"  # Only needed if using OpenAI guidance
```

### Starting the Service

#### Development Mode (with auto-reload):
```bash
python server.py
```

The service will start on `http://0.0.0.0:5002`

#### Production Mode (using uvicorn):
```bash
uvicorn server:app --host 0.0.0.0 --port 5002
```

#### Using run_all.py (if integrated):
The service can be started alongside other services using the main `run_all.py` script.

## API Endpoints

### `GET /`
Health check and service information.

**Response:**
```json
{
  "message": "Content Sharpening Service",
  "status": "running",
  "version": "1.0.0"
}
```

### `GET /health`
Simple health check endpoint.

**Response:**
```json
{
  "status": "healthy"
}
```

### `POST /enhance`
Upload a video file for enhancement.

**Request:**
- `file` (multipart/form-data): Video file to enhance
- `enhancement_level` (form field, optional): `"light"`, `"medium"`, or `"aggressive"` (default: `"medium"`)
- `enable_super_resolution` (form field, optional): Boolean (default: `true`)
- `enable_color_grading` (form field, optional): Boolean (default: `true`)
- `enable_stabilization` (form field, optional): Boolean (default: `true`)
- `enable_denoising` (form field, optional): Boolean (default: `true`)
- `target_resolution` (form field, optional): Target resolution string (e.g., `"1080p"`, `"4k"`)
- `use_openai_guidance` (form field, optional): Boolean (default: `false`)

**Response:**
```json
{
  "job_id": "uuid-string",
  "status": "queued",
  "message": "Video uploaded successfully. Processing started."
}
```

**Example using curl:**
```bash
curl -X POST "http://localhost:5002/enhance" \
  -F "file=@video.mp4" \
  -F "enhancement_level=medium" \
  -F "enable_super_resolution=true" \
  -F "enable_color_grading=true"
```

### `GET /status/{job_id}`
Get the status of an enhancement job.

**Response:**
```json
{
  "job_id": "uuid-string",
  "status": "processing",
  "progress": 0.5,
  "message": "Enhancing video...",
  "output_path": null
}
```

**Status Values:**
- `queued`: Job is queued for processing
- `processing`: Video is being enhanced
- `completed`: Enhancement finished successfully
- `failed`: Enhancement failed (check `message` for details)

### `GET /download/{job_id}`
Download the enhanced video file.

**Response:**
- Success: Video file (MP4)
- Error 404: Job not found
- Error 400: Job not completed yet

**Example:**
```bash
curl -O "http://localhost:5002/download/{job_id}"
```

## Enhancement Features

### Super-Resolution
Upscales video resolution using **Real-ESRGAN** (preferred, high quality) or OpenCV fallback (lower quality). Real-ESRGAN provides superior upscaling quality and is used automatically when the model is available. Can upscale by 4x with Real-ESRGAN or 2x with OpenCV fallback.

### Color Grading
Adjusts brightness, contrast, and saturation to improve visual appeal. Intensity varies by `enhancement_level`.

### Stabilization
Reduces camera shake and jitter using OpenCV's video stabilization algorithms.

### Denoising
Removes noise and artifacts from video frames using OpenCV filters.

### OpenAI Guidance (Optional)
When enabled, uses OpenAI API to analyze video content and provide content-aware enhancement suggestions. Requires `OPENAI_API_KEY` environment variable.

## Configuration

### Enhancement Levels

- **`light`**: Subtle enhancements, minimal changes
- **`medium`**: Balanced enhancements (default)
- **`aggressive`**: Strong enhancements, more noticeable changes

### Supported Video Formats

- MP4 (`.mp4`)
- AVI (`.avi`)
- MOV (`.mov`)
- MKV (`.mkv`)
- WebM (`.webm`)
- FLV (`.flv`)

Output format is always MP4.

## File Storage

- **Input files**: Stored in `services/content-sharpening/tmp/{job_id}_input.{ext}`
- **Output files**: Stored in `services/content-sharpening/tmp/{job_id}_output.mp4`
- **Temporary frames**: Created during processing, cleaned up automatically

## Error Handling

- Invalid file types return `400 Bad Request`
- Missing jobs return `404 Not Found`
- Processing errors are captured and returned in job status
- Failed jobs include error message in status response

## Production Considerations

### Current Limitations

1. **In-Memory Job Status**: Job status is stored in memory and will be lost on restart. For production:
   - Use Redis for job status storage
   - Use a database (PostgreSQL) for persistent job tracking
   - Implement job expiration/cleanup

2. **No Authentication**: Add authentication/authorization middleware

3. **File Cleanup**: Implement automatic cleanup of old input/output files

4. **Rate Limiting**: Add rate limiting to prevent abuse

5. **Queue Management**: Consider using a proper job queue (Celery, RQ) for better scalability

### Recommended Improvements

- Add database persistence for job status
- Implement file cleanup cron job
- Add authentication/API keys
- Add rate limiting
- Use proper job queue (Celery/RQ)
- Add metrics/monitoring
- Implement retry logic for failed jobs
- Add progress callbacks/webhooks

## Dependencies

Key dependencies (see `requirements.txt` for full list):
- `fastapi`: Web framework
- `uvicorn`: ASGI server
- `opencv-python`: Video processing
- `Pillow`: Image processing
- `numpy`: Numerical operations
- `realesrgan` (optional): Super-resolution models
- `openai` (optional): Content-aware guidance

## Testing

Run tests with pytest:
```bash
pytest tests/
```

## Troubleshooting

### Service won't start
- Check if port 5002 is available
- Verify all dependencies are installed
- Check Python version (3.8+)

### Enhancement fails
- Verify FFmpeg is installed and in PATH
- Check available disk space in `tmp/` directory
- Review error message in job status
- Check logs for detailed error information

### Super-resolution not working
- Real-ESRGAN is optional; service falls back to OpenCV upscaling
- **To use Real-ESRGAN**, download the model file:
  1. Download `RealESRGAN_x4plus.pth` from: https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth
  2. Place it in one of these locations:
     - `~/.cache/realesrgan/RealESRGAN_x4plus.pth` (recommended)
     - Current directory: `RealESRGAN_x4plus.pth`
     - `services/content-sharpening/models/RealESRGAN_x4plus.pth`
  3. The service will automatically detect and use the model
- Check that models are in expected location
- If model is not found, the service will use OpenCV upscaling (lower quality)

### OpenAI guidance not working
- Verify `OPENAI_API_KEY` environment variable is set
- Check API key is valid
- Service will continue without OpenAI if key is missing

## License

[Add your license information here]


