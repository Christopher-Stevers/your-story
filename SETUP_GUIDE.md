# Setup Guide

Quick setup guide for the monorepo with both services.

## Prerequisites

- Python 3.11+
- Docker and Docker Compose
- FFmpeg (for video processing - should be installed on server)

## Initial Setup

### 1. Clone and Install Dependencies

```powershell
# Install root dependencies
pip install -r requirements.txt

# Install dependencies for all services
python run.py install all
```

### 2. Configure Environment

Copy `.env.example` to `.env` and update with your values:

```powershell
# Copy example
cp .env.example .env

# Edit .env with your API keys and configuration
```

Required environment variables:
- `OPENAI_API_KEY` - For video-editing service
- Database and Kafka settings (defaults work with docker-compose)

### 3. Start Infrastructure

```powershell
# Start Postgres and Kafka
docker-compose up -d

# Verify services are running
docker-compose ps
```

### 4. Verify Services

```powershell
# List available services
python run.py list

# Should show:
# - content-indexing: content-indexing
# - video-editing: video-editing
```

## Running Services

### Video Editing Service

```powershell
# Start server (port 5000)
python run.py start video-editing

# Run tests
python run.py test video-editing
```

### Content Indexing Service

```powershell
# Start API server (port 5001)
python run.py start content-indexing

# In another terminal, start consumer worker
cd content-indexing
python kafka_consumer.py

# Run tests
python run.py test content-indexing
```

## Running Both Services

**Terminal 1:**
```powershell
python run.py start video-editing
```

**Terminal 2:**
```powershell
python run.py start content-indexing
```

**Terminal 3:**
```powershell
cd content-indexing
python kafka_consumer.py
```

## Testing

```powershell
# Test individual service
python run.py test video-editing
python run.py test content-indexing

# Test all services
python run.py test all
```

## Troubleshooting

### Port Already in Use
```powershell
# Use different ports
python run.py start video-editing --port 5002
python run.py start content-indexing --port 5003
```

### Kafka/Postgres Not Available
```powershell
# Check docker-compose status
docker-compose ps

# View logs
docker-compose logs kafka
docker-compose logs postgres

# Restart services
docker-compose restart
```

### Database Connection Issues
- Ensure Postgres is running: `docker-compose ps`
- Check `.env` has correct database credentials
- Database schema auto-initializes on first server start

### Kafka Connection Issues
- Ensure Kafka is running: `docker-compose ps`
- Check `.env` has `KAFKA_BOOTSTRAP_SERVERS=localhost:9092`
- Wait a few seconds after starting docker-compose for Kafka to be ready

## Next Steps

1. **Video Processing**: Install ML libraries for full video processing:
   ```powershell
   pip install scenedetect opencv-python ultralytics torch torchvision pydub
   ```

2. **Update video_processor.py**: Replace stub implementations with actual processing

3. **Configure Models**: Set up YOLO models and action recognition models

## Service URLs

- Video Editing API: http://localhost:5000
- Video Editing Docs: http://localhost:5000/docs
- Content Indexing API: http://localhost:5001
- Content Indexing Docs: http://localhost:5001/docs

