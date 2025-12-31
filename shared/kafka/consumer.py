"""
Kafka Consumer utilities.

This module provides functions to create Kafka consumers and process messages.

Environment Variables:
    KAFKA_BOOTSTRAP_SERVERS: Kafka broker addresses (default: localhost:9092)
    KAFKA_INDEXING_TOPIC: Default topic name (default: video-indexing-jobs)
    KAFKA_GROUP_ID: Consumer group ID (default: content-indexing-consumer)

Usage:
    >>> from shared.kafka import get_consumer, run_consumer
    >>> def process_message(msg_data):
    ...     print(f"Processing: {msg_data}")
    ...     return True
    >>> consumer = get_consumer("my-topic", "my-group")
    >>> run_consumer(consumer, process_message)
"""
from confluent_kafka import Consumer, KafkaError
import json
import os
import sys
from typing import Callable, Optional
from shared.utils import load_env

# Load environment variables
load_env()

# Kafka configuration
KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
DEFAULT_TOPIC = os.getenv("KAFKA_INDEXING_TOPIC", "video-indexing-jobs")
DEFAULT_GROUP_ID = os.getenv("KAFKA_GROUP_ID", "content-indexing-consumer")

def get_consumer(
    topic: str = None,
    group_id: str = None,
    auto_offset_reset: str = 'earliest',
    enable_auto_commit: bool = True
) -> Consumer:
    """
    Get or create a Kafka consumer.
    
    Args:
        topic: Topic name to subscribe to (defaults to KAFKA_INDEXING_TOPIC)
        group_id: Consumer group ID (defaults to KAFKA_GROUP_ID)
        auto_offset_reset: Offset reset policy (default: 'earliest')
        enable_auto_commit: Enable automatic offset commits (default: True)
    
    Returns:
        Consumer: Kafka consumer instance
        
    Raises:
        Exception: If consumer creation or subscription fails
        
    Example:
        >>> consumer = get_consumer("my-topic", "my-group")
        >>> consumer.subscribe(["my-topic"])
    """
    topic = topic or DEFAULT_TOPIC
    group_id = group_id or DEFAULT_GROUP_ID
    
    try:
        print(f"Creating Kafka consumer for topic '{topic}' with group '{group_id}'...", flush=True)
        print(f"Bootstrap servers: {KAFKA_BOOTSTRAP_SERVERS}", flush=True)
        
        consumer = Consumer({
            'bootstrap.servers': KAFKA_BOOTSTRAP_SERVERS,
            'group.id': group_id,
            'auto.offset.reset': auto_offset_reset,
            'enable.auto.commit': enable_auto_commit,
            # Add timeout to prevent hanging
            'session.timeout.ms': 10000,
            'request.timeout.ms': 5000,
            "max.poll.interval.ms": 600000,
        })
        
        consumer.subscribe([topic])
        print(f"Successfully subscribed to topic '{topic}'", flush=True)
        return consumer
    except Exception as e:
        print(f"Failed to create Kafka consumer: {e}", flush=True)
        raise

def run_consumer(
    consumer: Consumer,
    process_message_fn: Callable[[dict], bool],
    timeout: float = 1.0,
    stop_flag: Optional[Callable[[], bool]] = None
) -> None:
    """
    Run a Kafka consumer loop.
    
    This function continuously polls for messages and processes them
    using the provided callback function.
    
    Args:
        consumer: Kafka consumer instance
        process_message_fn: Callback function that processes messages.
                           Should accept a dict and return bool (success/failure)
        timeout: Poll timeout in seconds (default: 1.0)
        stop_flag: Optional callable that returns True when consumer should stop (default: None)
    
    Example:
        >>> def process(msg_data):
        ...     print(f"Got message: {msg_data}")
        ...     return True
        >>> consumer = get_consumer("my-topic", "my-group")
        >>> run_consumer(consumer, process)
    """
    # Get the topic from the consumer's subscription
    # consumer.subscription() returns a set of subscribed topics
    try:
        subscribed_topics = consumer.subscription()
        topic = list(subscribed_topics)[0] if subscribed_topics else DEFAULT_TOPIC
    except Exception as e:
        # Fallback to default topic if subscription check fails
        print(f"Warning: Could not get subscription, using default topic: {e}", flush=True)
        topic = DEFAULT_TOPIC
    
    print(f"Consumer started. Listening to topic: {topic}", flush=True)
    
    print(f"Bootstrap servers: {KAFKA_BOOTSTRAP_SERVERS}", flush=True)
    
    try:
        while True:
            # Check stop flag if provided
            if stop_flag and stop_flag():
                print("Stop flag set, shutting down consumer...", flush=True)
                break
            
            try:
                msg = consumer.poll(timeout=timeout)
            except Exception as e:
                # Handle consumer errors (e.g., consumer was closed)
                if stop_flag and stop_flag():
                    print("Consumer closed, shutting down...", flush=True)
                    break
                print(f"Error polling consumer: {e}", flush=True)
                # If consumer is closed, break the loop
                try:
                    # Try to check if consumer is still valid
                    consumer.list_topics(timeout=0.1)
                except Exception as check_error:
                    print(f"Consumer is no longer valid: {check_error}, exiting...", flush=True)
                    break
                # Continue polling if consumer is still valid
                continue
            
            if msg is None:
                continue
            
            if msg.error():
                if msg.error().code() == KafkaError._PARTITION_EOF:
                    # End of partition event
                    continue
                else:
                    print(f"Consumer error: {msg.error()}", flush=True)
                    continue
            
            # Parse message
            try:
                message_data = json.loads(msg.value().decode('utf-8'))
                success = process_message_fn(message_data)
                if not success:
                    print(f"Message processing failed: {message_data.get('message_id', 'unknown')}", flush=True)
            except json.JSONDecodeError as e:
                print(f"Error decoding message: {e}", flush=True)
                continue
            except Exception as e:
                print(f"Error processing message: {e}", file=sys.stderr, flush=True)
                continue
    
    except KeyboardInterrupt:
        print("\nShutting down consumer...", flush=True)
    except Exception as e:
        print(f"Unexpected error in consumer loop: {e}", flush=True)
        import traceback
        traceback.print_exc()
    finally:
        try:
            consumer.close()
        except Exception as e:
            print(f"Error closing consumer: {e}", flush=True)
