# Shared Packages

This directory contains shared packages used across all microservices in the monorepo.

## Packages

### utils

Common utility functions for environment variable loading and path resolution.

**Functions:**
- `load_env(override=False)`: Load environment variables from root `.env` file
- `get_root_dir()`: Get the root directory of the monorepo

**Example:**
```python
from shared.utils import load_env, get_root_dir

# Load environment variables
load_env()

# Get root directory
root = get_root_dir()
env_file = root / '.env'
```

### db

Database connection and models for PostgreSQL.

**Functions:**
- `get_db_connection()`: Get a PostgreSQL database connection
- `init_db()`: Initialize database schema (creates tables if they don't exist)
- `save_video_clip(clip_data)`: Save a processed video clip to the database

**Example:**
```python
from shared.db import get_db_connection, init_db, save_video_clip

# Initialize schema
init_db()

# Get connection
conn = get_db_connection()
cursor = conn.cursor()
cursor.execute("SELECT * FROM videos")
results = cursor.fetchall()
conn.close()

# Save clip
save_video_clip({
    "clip_id": "uuid",
    "video_id": "uuid",
    "user_id": "uuid",
    "storage_path": "/path/to/clip.mp4",
    "start_time_ms": 0,
    "end_time_ms": 5000,
    "objects": ["person", "car"],
    "description": "A person near a car"
})
```

**Environment Variables:**
- `POSTGRES_HOST` (default: localhost)
- `POSTGRES_PORT` (default: 5432)
- `POSTGRES_DB` (default: content_indexing)
- `POSTGRES_USER` (default: postgres)
- `POSTGRES_PASSWORD` (default: postgres)

### kafka

Kafka producer and consumer utilities for message queue communication.

**Producer Functions:**
- `get_producer(client_id=None)`: Get a Kafka producer instance
- `send_message(producer, topic, message, key=None, callback=None)`: Send a message to a topic
- `send_indexing_job(...)`: Convenience function for sending indexing jobs

**Consumer Functions:**
- `get_consumer(topic=None, group_id=None, ...)`: Get a Kafka consumer instance
- `run_consumer(consumer, process_message_fn, timeout=1.0)`: Run consumer loop

**Example - Producer:**
```python
from shared.kafka import get_producer, send_message

producer = get_producer("my-service")
send_message(
    producer,
    "my-topic",
    {"message": "data"},
    key="message-key"
)
producer.flush()
```

**Example - Consumer:**
```python
from shared.kafka import get_consumer, run_consumer

def process_message(message_data: dict) -> bool:
    print(f"Processing: {message_data}")
    # Process the message
    return True

consumer = get_consumer("my-topic", "my-group")
run_consumer(consumer, process_message)
```

**Environment Variables:**
- `KAFKA_BOOTSTRAP_SERVERS` (default: localhost:9092)
- `KAFKA_INDEXING_TOPIC` (default: video-indexing-jobs)
- `KAFKA_GROUP_ID` (default: content-indexing-consumer)

## Usage in Services

All shared packages automatically load environment variables from the root `.env` file on import. Simply import and use:

```python
from shared.utils import load_env
from shared.db import get_db_connection
from shared.kafka import get_producer
```

## Testing

Each shared package includes a hello world test:

```powershell
# Test shared/utils
python shared/utils/test_hello.py

# Test shared/db
python shared/db/test_hello.py

# Test shared/kafka
python shared/kafka/test_hello.py
```

