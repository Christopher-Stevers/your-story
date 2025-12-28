"""
Kafka Producer utilities.

This module provides functions to create Kafka producers and send messages.

Environment Variables:
    KAFKA_BOOTSTRAP_SERVERS: Kafka broker addresses (default: localhost:9092)
    KAFKA_INDEXING_TOPIC: Default topic name (default: video-indexing-jobs)

Usage:
    >>> from shared.kafka import get_producer, send_message
    >>> producer = get_producer()
    >>> send_message(producer, "my-topic", {"message": "data"}, "message-key")
"""
from confluent_kafka import Producer
import json
import os
from shared.utils import load_env

# Load environment variables
load_env()

# Kafka configuration
KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
DEFAULT_TOPIC = os.getenv("KAFKA_INDEXING_TOPIC", "video-indexing-jobs")

def get_producer(client_id: str = None) -> Producer:
    """
    Get or create a Kafka producer.
    
    Args:
        client_id: Optional client identifier. If not provided, uses a default.
    
    Returns:
        Producer: Kafka producer instance
        
    Example:
        >>> producer = get_producer("my-service-producer")
        >>> producer.produce("my-topic", value=b"message")
        >>> producer.flush()
    """
    config = {
        'bootstrap.servers': KAFKA_BOOTSTRAP_SERVERS,
        'client.id': client_id or 'kafka-producer'
    }
    return Producer(config)

def send_message(
    producer: Producer,
    topic: str,
    message: dict,
    key: str = None,
    callback=None
) -> None:
    """
    Send a message to a Kafka topic.
    
    Args:
        producer: Kafka producer instance
        topic: Topic name to send message to
        message: Dictionary containing message data
        key: Optional message key
        callback: Optional callback function for delivery confirmation
        
    Example:
        >>> producer = get_producer()
        >>> send_message(
        ...     producer,
        ...     "my-topic",
        ...     {"message_id": "123", "data": "value"},
        ...     key="123"
        ... )
        >>> producer.flush()
    """
    try:
        producer.produce(
            topic,
            key=key.encode('utf-8') if key else None,
            value=json.dumps(message).encode('utf-8'),
            callback=callback or _default_delivery_callback
        )
    except Exception as e:
        raise Exception(f"Failed to send message to Kafka: {str(e)}")

def _default_delivery_callback(err, msg):
    """Default callback for message delivery"""
    if err:
        print(f"Message delivery failed: {err}")
    else:
        print(f"Message delivered to {msg.topic()} [{msg.partition()}]")

# Convenience function for sending indexing jobs
def send_indexing_job(
    message_id: str,
    video_id: str,
    file_path: str,
    upload_start_time: float,
    upload_sent_time: float,
    user_id: str,
    topic: str = None,
    content_type: str = "video",
    image_id: str = None
) -> None:
    """
    Send an indexing job message to Kafka.
    
    This is a convenience function for sending video or image indexing jobs.
    
    Args:
        message_id: Unique message identifier
        video_id: Unique video identifier (from videos table) - required for videos
        file_path: Path to the uploaded file
        upload_start_time: Timestamp when upload started
        upload_sent_time: Timestamp when upload was sent to queue
        user_id: User identifier
        topic: Topic name (defaults to KAFKA_INDEXING_TOPIC)
        content_type: Type of content - "video" or "image" (default: "video")
        image_id: Unique image identifier (from images table) - required for images
    
    Example:
        >>> send_indexing_job(
        ...     "msg-123",
        ...     "video-456",
        ...     "/path/to/video.mp4",
        ...     1234567890.0,
        ...     1234567891.0,
        ...     "user-456",
        ...     content_type="video"
        ... )
    """
    producer = get_producer("content-indexing-producer")
    topic = topic or DEFAULT_TOPIC
    
    message = {
        "message_id": message_id,
        "file_path": file_path,
        "upload_start_time": upload_start_time,
        "upload_sent_time": upload_sent_time,
        "user_id": user_id,
        "content_type": content_type
    }
    
    # Add appropriate ID based on content type
    if content_type == "image":
        message["image_id"] = image_id
    else:
        message["video_id"] = video_id
    
    send_message(
        producer,
        topic,
        message,
        key=message_id,
        callback=lambda err, msg: _delivery_callback(err, msg, message_id)
    )
    
    # Wait for any outstanding messages to be delivered
    producer.flush()

def _delivery_callback(err, msg, message_id):
    """Callback for message delivery"""
    if err:
        print(f"Message {message_id} delivery failed: {err}")
    else:
        print(f"Message {message_id} delivered to {msg.topic()} [{msg.partition()}]")
