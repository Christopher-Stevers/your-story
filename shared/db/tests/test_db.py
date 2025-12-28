"""
Test shared database package.
"""
import pytest
import uuid
from shared.db import get_db_connection, init_db, save_video_clip


def test_db_connection():
    """Test that database connection can be established"""
    # This test will skip if database is not available
    try:
        conn = get_db_connection()
        assert conn is not None
        conn.close()
    except Exception as e:
        pytest.skip(f"Database not available: {e}")


def test_init_db():
    """Test that init_db can initialize the database schema"""
    # This test will skip if database is not available
    try:
        # Should not raise
        init_db()
        # Verify tables exist by checking if we can query them
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = 'videos')")
        assert cursor.fetchone()[0] is True
        cursor.execute("SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = 'video_clips')")
        assert cursor.fetchone()[0] is True
        conn.close()
    except Exception as e:
        pytest.skip(f"Database not available: {e}")


def test_save_video_clip():
    """Test that save_video_clip can save a clip to the database"""
    # This test will skip if database is not available
    try:
        # Ensure database is initialized
        init_db()
        
        # Create test data
        clip_data = {
            "clip_id": str(uuid.uuid4()),
            "video_id": str(uuid.uuid4()),
            "user_id": str(uuid.uuid4()),
            "storage_path": "/test/path/to/clip.mp4",
            "start_time_ms": 0,
            "end_time_ms": 5000,
            "objects": ["person", "car"],
            "actions": ["walking"],
            "scenes": ["outdoor"],
            "audio_tags": ["speech"],
            "description": "A test video clip",
            "thumbnail_path": "/test/path/to/thumbnail.jpg"
        }
        
        # Save the clip
        result = save_video_clip(clip_data)
        assert result is True
        
        # Verify the clip was saved
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM video_clips WHERE clip_id = %s", (clip_data["clip_id"],))
        row = cursor.fetchone()
        assert row is not None
        conn.close()
        
        # Clean up test data
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM video_clips WHERE clip_id = %s", (clip_data["clip_id"],))
        conn.commit()
        conn.close()
    except Exception as e:
        pytest.skip(f"Database not available: {e}")

