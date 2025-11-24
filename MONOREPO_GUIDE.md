# Monorepo Command Runner Guide

This monorepo uses a command runner (`run.py`) to manage multiple services from the root directory.

## Services

- **video-editing**: FastAPI service for video/audio editing with MCP integration (port 5000)
- **content-indexing**: FastAPI service for video/audio indexing with Kafka and Postgres (port 5001)

## Quick Start

### List Available Services
```powershell
python run.py list
```

### Run Servers

**Video Editing Service:**
```powershell
# Start video-editing service on default port (5000)
python run.py start video-editing

# Start on custom port
python run.py start video-editing --port 5000

# Or use the server command (alias)
python run.py server video-editing --port 5000
```

**Content Indexing Service:**
```powershell
# Start content-indexing service on default port (5001)
python run.py start content-indexing

# Start on custom port
python run.py start content-indexing --port 5001
```

**Run Both Services:**
```powershell
# Start video-editing in one terminal
python run.py start video-editing

# Start content-indexing in another terminal
python run.py start content-indexing
```

### Run Tests

**Individual Service Tests:**
```powershell
# Run all tests in video-editing service
python run.py test video-editing

# Run all tests in content-indexing service
python run.py test content-indexing

# Run specific test in video-editing
python run.py test video-editing -- -k "test_home" -v

# Run specific test in content-indexing
python run.py test content-indexing -- -k "test_home" -v

# Pass pytest arguments
python run.py test video-editing -- -v --tb=short --cov
python run.py test content-indexing -- -v --tb=short
```

**Run All Tests:**
```powershell
# Run tests in all services
python run.py test all
```

### Install Dependencies
```powershell
# Install for one service
python run.py install video-editing

# Install for all services
python run.py install all
```

## Using Wrappers

### PowerShell (Windows)
```powershell
.\run.ps1 start video-editing
.\run.ps1 test video-editing
.\run.ps1 test video-editing -- -v
```

### Bash (Linux/macOS)
```bash
./run.sh start video-editing
./run.sh test video-editing
./run.sh test video-editing -- -v
```

## Service Discovery

The runner automatically discovers services by looking for:
- Directories containing `server.py` (for FastAPI services)
- Directories containing `requirements.txt`

You can also manually configure services in `run.py` in the `SERVICES` dictionary.

## Adding New Services

1. Create a new directory (e.g., `my-new-service/`)
2. Add `server.py` or `requirements.txt` to the directory
3. The runner will auto-discover it, or you can add it to `SERVICES` in `run.py`

## Environment Variables

- `.env` file should be in the root directory
- Services automatically load `.env` from root using `python-dotenv`
- Each service can have its own configuration in the service directory

## Docker Services

The monorepo includes a `docker-compose.yml` for shared infrastructure:

### Start Infrastructure Services
```powershell
# Start Postgres and Kafka
docker-compose up -d

# Check status
docker-compose ps

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

### Services Provided:
- **Postgres**: Database for content-indexing (port 5432)
- **Kafka**: Message broker for job queue (port 9092)
- **Zookeeper**: Required for Kafka

### Environment Variables

Create a `.env` file in the root directory:

```env
# Database (for content-indexing)
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=content_indexing
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres

# Kafka (for content-indexing)
KAFKA_BOOTSTRAP_SERVERS=localhost:9092
KAFKA_INDEXING_TOPIC=video-indexing-jobs
KAFKA_GROUP_ID=content-indexing-consumer

# OpenAI (for video-editing)
OPENAI_API_KEY=your-api-key-here

# MCP Server (for video-editing)
MCP_SERVER_URL=http://localhost:8005
```

## Content Indexing Service

### Architecture

The content-indexing service consists of:

1. **API Server** (`server.py`): FastAPI server for uploading videos
2. **Kafka Producer** (`kafka_producer.py`): Sends indexing jobs to Kafka
3. **Kafka Consumer** (`kafka_consumer.py`): Worker that processes jobs
4. **Video Processor** (`video_processor.py`): Handles scene detection, object detection, etc.
5. **Database** (`database.py`): Postgres models and connection

### Running the Consumer Worker

```powershell
# From content-indexing directory
cd content-indexing
python kafka_consumer.py

# Or from root
python -m content-indexing.kafka_consumer
```

### API Endpoints

- `GET /` - Service info
- `GET /health` - Health check
- `POST /upload` - Upload video/audio for indexing
- `GET /clips` - Get indexed video clips

## Examples

**Video Editing Service:**
```powershell
# Start video-editing service
python run.py start video-editing

# Run tests
python run.py test video-editing

# Run specific test
python run.py test video-editing -- -k "test_home" -v
```

**Content Indexing Service:**
```powershell
# Start infrastructure first
docker-compose up -d

# Start content-indexing API server
python run.py start content-indexing

# In another terminal, start the consumer worker
cd content-indexing
python kafka_consumer.py

# Run tests
python run.py test content-indexing
```

**Both Services:**
```powershell
# Install dependencies for all services
python run.py install all

# Run tests for all services
python run.py test all

# List all available services
python run.py list
```

## Troubleshooting

### Command not found
The runner automatically uses `python -m` for commands like `pytest` and `uvicorn` if they're not in PATH.

### Virtual Environment
The runner automatically uses the venv Python if available at `venv/Scripts/python.exe` (Windows) or `venv/bin/python` (Linux/macOS).

### Port conflicts
Use `--port` to specify a different port:
```powershell
python run.py start video-editing --port 5001
```

