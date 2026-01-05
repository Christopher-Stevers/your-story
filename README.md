# My Story Monorepo - Microservices Architecture

A Python monorepo containing multiple microservices for video editing and content indexing, with shared packages for common functionality.

## Architecture

```
.
├── frontend/                  # Frontend applications
│   └── marketing-site/       # Astro marketing website
├── shared/                    # Shared packages
│   ├── utils/                # Common utilities (env loading, paths)
│   ├── db/                   # Database connection & models
│   └── kafka/                # Kafka producer/consumer utilities
├── services/                  # Microservices
│   ├── video-editing/        # Video editing service (port 5000)
│   ├── content-indexing/     # Content indexing service (port 5001)
│   ├── content-sharpening/   # Video enhancement service (port 5002)
│   ├── content-planning/     # Video planning service (port 5003)
│   └── execute_create_clip/  # Video creation orchestration (port 5004)
├── docker-compose.yml        # Infrastructure (Postgres, Kafka)
├── run_all.py                # Root orchestrator to start all services
└── requirements.txt          # Root dependencies
```

## Services Overview

### Video Editing Service (Port 5000)
**Purpose:** Natural language video editing using GPT-4 and MCP tools.

**Usage:**
- Upload files and describe edits in natural language
- Endpoint: `POST /handle-chat-request` with files and text prompt
- Example: "Combine these two videos with a fade transition"

**Key Features:**
- GPT-4 integration for understanding natural language commands
- MCP (Model Context Protocol) tools for video operations
- Supports video combining, audio modifications, transitions

---

### Content Indexing Service (Port 5001)
**Purpose:** Upload, convert, and index video/audio/image files.

**Usage:**
- Upload files via `POST /upload` or web UI at `http://localhost:5001/`
- Files are converted to standard formats (MP4, WebP)
- Metadata extracted and stored in PostgreSQL
- Processing jobs sent to Kafka for async indexing

**Key Features:**
- Multi-format support (video, audio, images, ZIP archives)
- Automatic format conversion
- Metadata extraction (duration, resolution, etc.)
- Kafka-based async processing

---

### Content Sharpening Service (Port 5002)
**Purpose:** AI-powered video enhancement and quality improvement.

**Usage:**
- Upload video via `POST /enhance`
- Returns enhanced video with improved quality
- Uses AI models (GFPGAN, RealESRGAN) for upscaling and enhancement

**Key Features:**
- Face restoration and enhancement
- Video upscaling
- Quality improvement while maintaining realism
- Background job processing

---

### Content Planning Service (Port 5003)
**Purpose:** Generate video plans for businesses using LLM.

**Usage:**
- Create business: `POST /businesses?user_id=<id>`
- Generate plan: `POST /plans/generate?user_id=<id>` with `business_id`
- Get plans: `GET /plans?user_id=<id>`

**Key Features:**
- Business profile management
- LLM-generated video plans based on business descriptions
- Automated cron-based planning (runs daily at 2 AM)
- Plan approval workflow

---

### Execute Create Clip Service (Port 5004)
**Purpose:** End-to-end video creation orchestration from prompts.

**Usage:**
- Submit request: `POST /api/create-clip` with business info and email
- Check status: `GET /api/status/{job_id}`
- Web UI available at `http://localhost:5004/`

**Key Features:**
- Orchestrates content-planning and video-editing services
- Converts plans to natural language prompts
- Executes video creation workflow
- Sends completed videos via email
- Job status tracking

---

## Quick Start

### 1. Install Dependencies

**One command to install all dependencies (root + all services):**

```powershell
pip install -r requirements.txt -r services/video-editing/requirements.txt -r services/content-indexing/requirements.txt -r services/content-planning/requirements.txt -r services/content-sharpening/requirements.txt -r services/execute_create_clip/requirements.txt
```

**Or install individually:**

```powershell
# Install root dependencies
pip install -r requirements.txt

# Install service-specific dependencies
pip install -r services/video-editing/requirements.txt
pip install -r services/content-indexing/requirements.txt
pip install -r services/content-planning/requirements.txt
pip install -r services/content-sharpening/requirements.txt
pip install -r services/execute_create_clip/requirements.txt
```

### 2. Start Infrastructure

```powershell
# Start Postgres and Kafka
docker-compose up -d

# Verify services are running
docker-compose ps
```

### 3. Configure Environment

Create a `.env` file in the root directory with the following environment variables:

```env
# ============================================
# Database Configuration (Required)
# ============================================
# PostgreSQL connection settings
# These must match your docker-compose.yml or actual database configuration
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=content_indexing
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres

# ============================================
# Kafka Configuration (Required)
# ============================================
# Kafka broker connection
# Must match your docker-compose.yml or actual Kafka broker address
KAFKA_BOOTSTRAP_SERVERS=localhost:9092

# Kafka topic for video indexing jobs
KAFKA_INDEXING_TOPIC=video-indexing-jobs

# Consumer group ID for Kafka consumers
KAFKA_GROUP_ID=content-indexing-consumer

# ============================================
# OpenAI Configuration (Required for video-editing service)
# ============================================
# OpenAI API key for GPT-4 integration
# Get your API key from: https://platform.openai.com/api-keys
OPENAI_API_KEY=your-api-key-here

# ============================================
# MCP Configuration (Optional for video-editing service)
# ============================================
# Model Context Protocol server URL
# Only needed if using MCP tools with video-editing service
# Default: http://localhost:8005
MCP_URL=http://localhost:8005
```

#### Environment Variable Reference

**Database Variables** (used by `shared/db`):
- `POSTGRES_HOST` - Database host (default: `localhost`)
- `POSTGRES_PORT` - Database port (default: `5432`)
- `POSTGRES_DB` - Database name (default: `content_indexing`)
- `POSTGRES_USER` - Database user (default: `postgres`)
- `POSTGRES_PASSWORD` - Database password (default: `postgres`)

**Kafka Variables** (used by `shared/kafka`):
- `KAFKA_BOOTSTRAP_SERVERS` - Kafka broker addresses (default: `localhost:9092`)
- `KAFKA_INDEXING_TOPIC` - Topic name for indexing jobs (default: `video-indexing-jobs`)
- `KAFKA_GROUP_ID` - Consumer group ID (default: `content-indexing-consumer`)

**OpenAI Variables** (used by `services/video-editing`):
- `OPENAI_API_KEY` - **REQUIRED** - Your OpenAI API key for GPT-4 integration

**MCP Variables** (used by `services/video-editing`):
- `MCP_URL` - Model Context Protocol server URL (default: `http://localhost:8005`)

> **Note:** All environment variables are loaded from the root `.env` file automatically. If a variable is not set, the default value (if any) will be used. The `OPENAI_API_KEY` is required for the video-editing service to function.

### 4. Run All Services

```powershell
# Start all microservices with a single command
python run_all.py
```

This will start:
- Video Editing Service on http://localhost:5000
- Content Indexing Service on http://localhost:5001
- Content Sharpening Service on http://localhost:5002
- Content Planning Service on http://localhost:5003
- Execute Create Clip Service on http://localhost:5004

### 5. Run Individual Services

```powershell
# Start only video-editing service
python run_all.py --service video-editing

# Start only content-indexing service
python run_all.py --service content-indexing

# Start only content-planning service
python run_all.py --service content-planning

# Start only content-sharpening service
python run_all.py --service content-sharpening

# Start only execute-create-clip service
python run_all.py --service execute-create-clip

# Start with custom port
python run_all.py --service video-editing --port 5002
```

### 6. Restart Services Manually

If you need to restart a service manually in a new terminal window, navigate to the project root directory and use these commands:

**Video Editing Service (Port 5000):**
```cmd
set PYTHONPATH=%CD% && set PYTHONUNBUFFERED=1 && cd /d %CD% && py -m uvicorn server:app --app-dir "services\video-editing" --host 0.0.0.0 --port 5000 --reload
```

**Content Indexing Service (Port 5001):**
```cmd
set PYTHONPATH=%CD% && set PYTHONUNBUFFERED=1 && cd /d %CD% && py -m uvicorn server:app --app-dir "services\content-indexing" --host 0.0.0.0 --port 5001 --reload
```

**Content Sharpening Service (Port 5002):**
```cmd
set PYTHONPATH=%CD% && set PYTHONUNBUFFERED=1 && cd /d %CD% && py -m uvicorn server:app --app-dir "services\content-sharpening" --host 0.0.0.0 --port 5002 --reload
```

**Content Planning Service (Port 5003):**
```cmd
set PYTHONPATH=%CD% && set PYTHONUNBUFFERED=1 && cd /d %CD% && py -m uvicorn server:app --app-dir "services\content-planning" --host 0.0.0.0 --port 5003 --reload
```

**Execute Create Clip Service (Port 5004):**
```cmd
set PYTHONPATH=%CD% && set PYTHONUNBUFFERED=1 && cd /d %CD% && py -m uvicorn server:app --app-dir "services\execute_create_clip" --host 0.0.0.0 --port 5004 --reload
```

> **Note:** 
> - Make sure you're in the project root directory when running these commands
> - `%CD%` is a Windows environment variable that expands to the current directory
> - `py` is the Windows Python launcher - if it's not available, use `python` instead
> - These commands will start the service with hot reload enabled (`--reload` flag)

## Running Tests

### Run Tests from Service Root

Each service has its own test suite that can be run from the service directory:

```powershell
# Video Editing Service
cd services/video-editing
pytest

# Content Indexing Service
cd services/content-indexing
pytest
```

### Run Tests from Root

```powershell
# Run all tests
pytest

# Run specific service tests
pytest services/video-editing/tests
pytest services/content-indexing/tests
```

## Services

### Video Editing Service

**Port:** 5000  
**Endpoints:**
- `GET /` - Home endpoint
- `GET /health` - Health check
- `POST /handle-chat-request` - Handle chat requests with file uploads
- `GET /docs` - Swagger UI documentation

**Features:**
- OpenAI GPT integration
- MCP (Model Context Protocol) tool integration
- File upload and processing

### Content Indexing Service

**Port:** 5001  
**Endpoints:**
- `GET /` - Home endpoint
- `GET /health` - Health check
- `POST /upload` - Upload video/audio for indexing
- `GET /clips` - Get indexed video clips

**Features:**
- Video/audio upload and processing
- Kafka-based job queue
- PostgreSQL storage

**Consumer Worker:**

The content-indexing service also includes a Kafka consumer worker that processes indexing jobs:

```powershell
cd services/content-indexing
python kafka_consumer.py
```

## Marketing Site

The marketing site is located in `frontend/marketing-site/` and built with Astro. It's a multi-page marketing website targeting small businesses, showcasing the end-to-end workflow from raw content to daily polished clips.

### Running the Marketing Site

```powershell
cd frontend/marketing-site
npm install
npm run dev
```

The site will be available at `http://localhost:4321` (Astro's default port).

### Building for Production

```powershell
npm run build
```

The built site will be in `dist/` directory and can be deployed to any static hosting service.

### Pages

- **Home** (`/`) - Hero section, value proposition, how it works, and key benefits
- **Features** (`/features`) - Detailed feature descriptions
- **Pricing** (`/pricing`) - Pricing tiers and feature comparison
- **Contact** (`/contact`) - Contact form and information

## Shared Packages

### shared/utils

Common utilities for environment variable loading and path resolution.

**Usage:**
```python
from shared.utils import load_env, get_root_dir

# Load environment variables from root .env
load_env()

# Get root directory
root = get_root_dir()
env_path = root / '.env'
```

### shared/db

Database connection and models for PostgreSQL.

**Usage:**
```python
from shared.db import get_db_connection, init_db, save_video_clip

# Initialize database schema
init_db()

# Get database connection
conn = get_db_connection()
cursor = conn.cursor()
cursor.execute("SELECT * FROM videos")
conn.close()

# Save video clip
clip_data = {
    "clip_id": "uuid",
    "video_id": "uuid",
    "user_id": "uuid",
    "storage_path": "/path/to/clip.mp4",
    "start_time_ms": 0,
    "end_time_ms": 5000,
    "description": "A video clip"
}
save_video_clip(clip_data)
```

**Environment Variables:**
- `POSTGRES_HOST` (default: localhost)
- `POSTGRES_PORT` (default: 5432)
- `POSTGRES_DB` (default: content_indexing)
- `POSTGRES_USER` (default: postgres)
- `POSTGRES_PASSWORD` (default: postgres)

### shared/kafka

Kafka producer and consumer utilities.

**Usage - Producer:**
```python
from shared.kafka import get_producer, send_message, send_indexing_job

# Get producer
producer = get_producer("my-service-producer")

# Send generic message
send_message(
    producer,
    "my-topic",
    {"message": "data"},
    key="message-key"
)
producer.flush()

# Send indexing job (convenience function)
send_indexing_job(
    message_id="msg-123",
    file_path="/path/to/video.mp4",
    upload_start_time=1234567890.0,
    upload_sent_time=1234567891.0,
    user_id="user-456"
)
```

**Usage - Consumer:**
```python
from shared.kafka import get_consumer, run_consumer

def process_message(message_data: dict) -> bool:
    """Process a message"""
    print(f"Processing: {message_data}")
    return True

# Get consumer
consumer = get_consumer("my-topic", "my-group")

# Run consumer loop
run_consumer(consumer, process_message)
```

**Environment Variables:**
- `KAFKA_BOOTSTRAP_SERVERS` (default: localhost:9092)
- `KAFKA_INDEXING_TOPIC` (default: video-indexing-jobs)
- `KAFKA_GROUP_ID` (default: content-indexing-consumer)

## Adding a New Service

1. Create service directory: `services/my-new-service/`
2. Create `server.py` with FastAPI app
3. Create `requirements.txt` with service dependencies
4. Create `tests/` directory with test files
5. Add service to `run_all.py` SERVICES configuration
6. Use shared packages for common functionality:

```python
from shared.utils import load_env
from shared.db import get_db_connection
from shared.kafka import get_producer
```

## Development

### Project Structure

- Each service is self-contained in its own directory
- Shared packages provide common functionality
- Tests are located in each service's `tests/` directory
- All services use environment variables from root `.env` file

### Communication Between Services

Services can communicate via:
- **HTTP**: Direct HTTP calls between services
- **Kafka**: Message queue for asynchronous processing
- **Database**: Shared PostgreSQL database

## Troubleshooting

### Services won't start

- Check that ports 5000 and 5001 are available
- Verify dependencies are installed: `pip install -r requirements.txt`
- Check that infrastructure is running: `docker-compose ps`

### Database connection errors

- Verify Postgres is running: `docker-compose ps`
- Check environment variables in `.env` file
- Verify database credentials match docker-compose.yml

### Kafka connection errors

- Verify Kafka is running: `docker-compose ps`
- Check `KAFKA_BOOTSTRAP_SERVERS` in `.env`
- Ensure Kafka is healthy: `docker-compose logs kafka`

## License

[Add your license here]

