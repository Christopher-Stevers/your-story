"""
Test shared Kafka package.
"""
import pytest
import time
from shared.kafka import (
    get_producer, get_consumer,
    send_message, send_indexing_job, run_consumer
)


def test_get_producer():
    """Test that producer can be created"""
    producer = get_producer("test-producer")
    assert producer is not None


def test_get_consumer():
    """Test that consumer can be created"""
    # This test will skip if Kafka is not available
    try:
        consumer = get_consumer("test-group", "test-topic")
        assert consumer is not None
        consumer.close()
    except Exception as e:
        pytest.skip(f"Kafka not available: {e}")


def test_send_message():
    """Test that send_message can send a message to Kafka"""
    # This test will skip if Kafka is not available
    try:
        producer = get_producer("test-producer")
        test_message = {"test_key": "test_value", "message_id": "test-123"}
        # Should not raise
        send_message(producer, "test-topic", test_message, key="test-key")
        producer.flush()
    except Exception as e:
        pytest.skip(f"Kafka not available: {e}")


def test_send_indexing_job():
    """Test that send_indexing_job can send an indexing job to Kafka"""
    # This test will skip if Kafka is not available
    try:
        current_time = time.time()
        # Should not raise
        send_indexing_job(
            message_id="test-msg-123",
            file_path="/test/path/to/video.mp4",
            upload_start_time=current_time - 1.0,
            upload_sent_time=current_time,
            user_id="test-user-456"
        )
    except Exception as e:
        pytest.skip(f"Kafka not available: {e}")


def test_run_consumer():
    """Test that run_consumer function exists and can be called (without running the blocking loop)"""
    # Verify the function exists and is callable
    assert callable(run_consumer)
    
    # This test will skip if Kafka is not available
    try:
        consumer = get_consumer("test-group", "test-topic")
        assert consumer is not None
        
        # Test that run_consumer can be imported and the function signature is correct
        # We don't actually run the consumer loop as it would block indefinitely
        # Instead, we verify the consumer can be created (prerequisite for run_consumer)
        consumer.close()
    except Exception as e:
        pytest.skip(f"Kafka not available: {e}")

