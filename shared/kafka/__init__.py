"""
Shared Kafka package for microservices.

Provides Kafka producer and consumer utilities for message queue communication.
All services can use this package to send and receive messages via Kafka.

Environment Variables:
    KAFKA_BOOTSTRAP_SERVERS: Kafka broker addresses (default: localhost:9092)
    KAFKA_INDEXING_TOPIC: Topic name for indexing jobs (default: video-indexing-jobs)
    KAFKA_GROUP_ID: Consumer group ID (default: content-indexing-consumer)

Usage - Producer:
    >>> from shared.kafka import get_producer, send_message, send_indexing_job
    >>> producer = get_producer()
    >>> send_message(producer, "my-topic", {"key": "value"})
    >>> # Or use convenience function for indexing jobs
    >>> send_indexing_job("msg-123", "/path/to/video.mp4", 1234567890.0, 1234567891.0, "user-456")

Usage - Consumer:
    >>> from shared.kafka import get_consumer, run_consumer
    >>> consumer = get_consumer("my-topic", "my-group")
    >>> run_consumer(consumer, process_message_callback)
"""
from shared.kafka.producer import get_producer, send_message, send_indexing_job
from shared.kafka.consumer import get_consumer, run_consumer
from shared.utils import load_env

# Ensure environment is loaded
load_env()

__all__ = ['get_producer', 'send_message', 'send_indexing_job', 'get_consumer', 'run_consumer']
