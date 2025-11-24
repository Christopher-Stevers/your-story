# Content Indexing Service

Service for uploading and indexing video/audio content with scene detection, object detection, and metadata extraction.

## Architecture

- **API Server**: FastAPI server for uploading videos (`server.py`)
- **Kafka Producer**: Sends indexing jobs to message queue (`kafka_producer.py`)
- **Kafka Consumer**: Worker that processes jobs (`kafka_consumer.py`)
- **Video Processor**: Handles video processing (`video_processor.py`)
- **Database**: Postgres models and connection (`database.py`)

## Prerequisites

1. Docker and Docker Compose (for Postgres and Kafka)
2. Python 3.11+
3. FFmpeg (for video conversion - should be installed on server)

## Setup

### 1. Start Infrastructure

```powershell
# From root directory
docker-compose up -d
```

This starts:
- Postgres on port 5432
- Kafka on port 9092
- Zookeeper (required for Kafka)

### 2. Install Dependencies

```powershell
# From root directory
python run.py install content-indexing

# Or manually
cd content-indexing
pip install -r requirements.txt
```

### 3. Initialize Database

The database schema is automatically initialized when the server starts.

### 4. Start Services

**Start API Server:**
```powershell
# From root
python run.py start content-indexing

# Or manually
cd content-indexing
uvicorn server:app --host 0.0.0.0 --port 5001 --reload
```

**Start Consumer Worker:**
```powershell
# From content-indexing directory
cd content-indexing
python kafka_consumer.py
```

## API Endpoints

- `GET /` - Service information
- `GET /health` - Health check
- `POST /upload` - Upload video/audio file for indexing
- `GET /clips` - Get indexed video clips (with optional filters)

## Usage

### Upload a Video

```powershell
# Using curl
curl -X POST "http://localhost:5001/upload" \
  -F "file=@video.mp4" \
  -F "user_id=user-123"

# Using Python
import requests

with open("video.mp4", "rb") as f:
    response = requests.post(
        "http://localhost:5001/upload",
        files={"file": f},
        data={"user_id": "user-123"}
    )
```

### Get Indexed Clips

```powershell
# Get all clips
curl "http://localhost:5001/clips"

# Get clips for specific video
curl "http://localhost:5001/clips?video_id=video-123"

# Get clips for specific user
curl "http://localhost:5001/clips?user_id=user-123"
```

## Processing Pipeline

1. **Upload**: File is uploaded and saved to `tmp/` with UUID name
2. **Queue**: Job is sent to Kafka with file path and metadata
3. **Process**: Consumer worker picks up job and:
   - Detects scene boundaries
   - Extracts objects using YOLO
   - Detects actions
   - Classifies audio
   - Generates descriptions
   - Creates thumbnails
4. **Store**: Results are saved to Postgres

## Database Schema

See `database.py` for the full schema. Main tables:

- `videos`: Original video uploads
- `video_clips`: Processed clips with metadata

## Environment Variables

Set in root `.env` file:

```env
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=content_indexing
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres

KAFKA_BOOTSTRAP_SERVERS=localhost:9092
KAFKA_INDEXING_TOPIC=video-indexing-jobs
KAFKA_GROUP_ID=content-indexing-consumer
```

## Testing

```powershell
# From root
python run.py test content-indexing

# Or manually
cd content-indexing
pytest -v
```

## Future Enhancements

The video processing currently uses stub implementations. To enable full processing:

1. Install video processing libraries:
   ```powershell
   pip install scenedetect opencv-python ultralytics torch torchvision pydub
   ```

2. Update `video_processor.py` to use actual implementations

3. Configure YOLO models and action recognition models

