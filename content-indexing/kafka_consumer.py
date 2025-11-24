"""
Kafka Consumer Worker for processing video indexing jobs.

This worker:
1. Consumes jobs from Kafka
2. Downloads/processes the video
3. Performs scene detection, object detection, etc.
4. Stores results in Postgres
"""
from confluent_kafka import Consumer, KafkaError
from pathlib import Path
import json
import os
import sys
from dotenv import load_dotenv

from video_processor import process_video
from database import get_db_connection

# Load .env from root directory
root_dir = Path(__file__).parent.parent
load_dotenv(root_dir / '.env')

# Kafka configuration
KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
KAFKA_TOPIC = os.getenv("KAFKA_INDEXING_TOPIC", "video-indexing-jobs")
KAFKA_GROUP_ID = os.getenv("KAFKA_GROUP_ID", "content-indexing-consumer")

def get_consumer():
    """Get or create Kafka consumer"""
    consumer = Consumer({
        'bootstrap.servers': KAFKA_BOOTSTRAP_SERVERS,
        'group.id': KAFKA_GROUP_ID,
        'auto.offset.reset': 'earliest',
        'enable.auto.commit': True
    })
    consumer.subscribe([KAFKA_TOPIC])
    return consumer

def process_message(message_data: dict):
    """
    Process a single indexing job message.
    
    Args:
        message_data: Dictionary containing job information
    """
    try:
        message_id = message_data.get("message_id")
        file_path = message_data.get("file_path")
        user_id = message_data.get("user_id")
        
        print(f"Processing job {message_id} for file {file_path}")
        
        # Process the video
        clips = process_video(file_path, user_id, message_id)
        
        print(f"Successfully processed {len(clips)} clips from {file_path}")
        
        return True
    
    except Exception as e:
        print(f"Error processing message: {e}", file=sys.stderr)
        return False

def run_consumer():
    """Run the Kafka consumer worker"""
    consumer = get_consumer()
    
    print(f"Consumer started. Listening to topic: {KAFKA_TOPIC}")
    print(f"Bootstrap servers: {KAFKA_BOOTSTRAP_SERVERS}")
    
    try:
        while True:
            msg = consumer.poll(timeout=1.0)
            
            if msg is None:
                continue
            
            if msg.error():
                if msg.error().code() == KafkaError._PARTITION_EOF:
                    # End of partition event
                    continue
                else:
                    print(f"Consumer error: {msg.error()}")
                    continue
            
            # Parse message
            try:
                message_data = json.loads(msg.value().decode('utf-8'))
                process_message(message_data)
            except json.JSONDecodeError as e:
                print(f"Error decoding message: {e}")
                continue
    
    except KeyboardInterrupt:
        print("\nShutting down consumer...")
    finally:
        consumer.close()

if __name__ == "__main__":
    run_consumer()

