"""
Kafka Producer for sending indexing jobs to the message queue.
"""
from confluent_kafka import Producer
from pathlib import Path
import json
import os
from dotenv import load_dotenv

# Load .env from root directory
root_dir = Path(__file__).parent.parent
load_dotenv(root_dir / '.env')

# Kafka configuration
KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
KAFKA_TOPIC = os.getenv("KAFKA_INDEXING_TOPIC", "video-indexing-jobs")

def get_producer():
    """Get or create Kafka producer"""
    return Producer({
        'bootstrap.servers': KAFKA_BOOTSTRAP_SERVERS,
        'client.id': 'content-indexing-producer'
    })

def send_indexing_job(
    message_id: str,
    file_path: str,
    upload_start_time: float,
    upload_sent_time: float,
    user_id: str
):
    """
    Send an indexing job to Kafka.
    
    Args:
        message_id: Unique message identifier
        file_path: Path to the uploaded file
        upload_start_time: Timestamp when upload started
        upload_sent_time: Timestamp when upload was sent to queue
        user_id: User identifier
    """
    producer = get_producer()
    
    message = {
        "message_id": message_id,
        "file_path": file_path,
        "upload_start_time": upload_start_time,
        "upload_sent_time": upload_sent_time,
        "user_id": user_id
    }
    
    try:
        # Produce message
        producer.produce(
            KAFKA_TOPIC,
            key=message_id,
            value=json.dumps(message).encode('utf-8'),
            callback=lambda err, msg: _delivery_callback(err, msg, message_id)
        )
        
        # Wait for any outstanding messages to be delivered
        producer.flush()
        
    except Exception as e:
        raise Exception(f"Failed to send message to Kafka: {str(e)}")

def _delivery_callback(err, msg, message_id):
    """Callback for message delivery"""
    if err:
        print(f"Message {message_id} delivery failed: {err}")
    else:
        print(f"Message {message_id} delivered to {msg.topic()} [{msg.partition()}]")

