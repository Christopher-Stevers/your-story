"""
Database connection and schema management.

This module provides functions to connect to PostgreSQL and initialize
the database schema. It uses environment variables for configuration.

Environment Variables:
    POSTGRES_HOST: Database host (default: localhost)
    POSTGRES_PORT: Database port (default: 5433)
    POSTGRES_DB: Database name (default: content_indexing)
    POSTGRES_USER: Database user (default: postgres)
    POSTGRES_PASSWORD: Database password (default: postgres)

Usage:
    >>> from shared.db import get_db_connection, init_db
    >>> init_db()  # Initialize schema
    >>> conn = get_db_connection()
    >>> cursor = conn.cursor()
    >>> cursor.execute("SELECT * FROM videos")
    >>> conn.close()
"""
import psycopg2
from psycopg2.extras import RealDictCursor
import os
from shared.utils import load_env

# Load environment variables
load_env()

# Database configuration
DB_HOST = os.getenv("POSTGRES_HOST", "localhost")
DB_PORT = os.getenv("POSTGRES_PORT", "5433")
DB_NAME = os.getenv("POSTGRES_DB", "content_indexing")
DB_USER = os.getenv("POSTGRES_USER", "postgres")
DB_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")

def get_db_connection():
    """
    Get a database connection to PostgreSQL.
    
    Returns:
        psycopg2.connection: Database connection object
        
    Example:
        >>> conn = get_db_connection()
        >>> cursor = conn.cursor()
        >>> cursor.execute("SELECT 1")
        >>> conn.close()
    """
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD
    )

def init_db():
    """
    Initialize database schema.
    
    Creates the following tables if they don't exist:
    - videos: Stores video metadata
    - video_clips: Stores processed video clips with metadata
    
    Also creates indexes for efficient querying.
    
    Raises:
        Exception: If schema initialization fails
        
    Example:
        >>> from shared.db import init_db
        >>> init_db()
        Database schema initialized successfully
    """
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        # Create videos table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS videos (
                video_id UUID PRIMARY KEY,
                user_id UUID NOT NULL,
                original_filename TEXT NOT NULL,
                storage_path TEXT NOT NULL,
                file_size BIGINT,
                duration_seconds FLOAT,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)
        
        # Create video_clips table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS video_clips (
                clip_id UUID PRIMARY KEY,
                video_id UUID NOT NULL,
                user_id UUID NOT NULL,
                
                -- pointer to extracted clip file
                storage_path TEXT NOT NULL,
                
                -- timestamps within the original long video
                start_time_ms INT NOT NULL,
                end_time_ms INT NOT NULL,
                duration_ms INT GENERATED ALWAYS AS (end_time_ms - start_time_ms) STORED,
                
                -- low-level data
                objects TEXT[] DEFAULT '{}',
                actions TEXT[] DEFAULT '{}',
                scenes TEXT[] DEFAULT '{}',
                
                -- optional audio classifications
                audio_tags TEXT[] DEFAULT '{}',
                
                -- high-level description for LLM retrieval
                description TEXT NOT NULL,
                
                -- thumbnails or keyframes
                thumbnail_path TEXT,
                
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                
                FOREIGN KEY (video_id) REFERENCES videos(video_id)
            )
        """)
        
        # Create indexes
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_video_clips_video_id 
            ON video_clips(video_id)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_video_clips_user_id 
            ON video_clips(user_id)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_video_clips_objects 
            ON video_clips USING GIN(objects)
        """)
        
        # Additional indexes for AI agent queries
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_video_clips_actions 
            ON video_clips USING GIN(actions)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_video_clips_scenes 
            ON video_clips USING GIN(scenes)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_video_clips_audio_tags 
            ON video_clips USING GIN(audio_tags)
        """)
        
        # Full-text search index on description for semantic search
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_video_clips_description_fts 
            ON video_clips USING GIN(to_tsvector('english', description))
        """)
        
        # Index on duration for range queries
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_video_clips_duration_ms 
            ON video_clips(duration_ms)
        """)
        
        # Create images table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS images (
                image_id UUID PRIMARY KEY,
                user_id UUID NOT NULL,
                original_filename TEXT NOT NULL,
                storage_path TEXT NOT NULL,
                file_size BIGINT,
                width INT,
                height INT,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)
        
        # Create image_clips table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS image_clips (
                clip_id UUID PRIMARY KEY,
                image_id UUID NOT NULL,
                user_id UUID NOT NULL,
                storage_path TEXT NOT NULL,
                objects TEXT[] DEFAULT '{}',
                actions TEXT[] DEFAULT '{}',
                scenes TEXT[] DEFAULT '{}',
                audio_tags TEXT[] DEFAULT '{}',
                description TEXT NOT NULL,
                thumbnail_path TEXT,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                FOREIGN KEY (image_id) REFERENCES images(image_id)
            )
        """)
        
        # Create indexes for images table
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_images_user_id 
            ON images(user_id)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_image_clips_image_id 
            ON image_clips(image_id)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_image_clips_user_id 
            ON image_clips(user_id)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_image_clips_objects 
            ON image_clips USING GIN(objects)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_image_clips_actions 
            ON image_clips USING GIN(actions)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_image_clips_scenes 
            ON image_clips USING GIN(scenes)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_image_clips_audio_tags 
            ON image_clips USING GIN(audio_tags)
        """)
        
        # Full-text search index on description for semantic search
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_image_clips_description_fts 
            ON image_clips USING GIN(to_tsvector('english', description))
        """)
        
        conn.commit()
        print("Database schema initialized successfully")
    
    except Exception as e:
        conn.rollback()
        print(f"Error initializing database: {e}")
        raise
    finally:
        conn.close()

def save_video_clip(clip_data: dict):
    """
    Save a processed video clip to the database.
    
    Args:
        clip_data: Dictionary containing clip information with keys:
            - clip_id: UUID of the clip
            - video_id: UUID of the parent video
            - user_id: UUID of the user
            - storage_path: Path to the clip file
            - start_time_ms: Start time in milliseconds
            - end_time_ms: End time in milliseconds
            - objects: List of detected objects
            - actions: List of detected actions
            - scenes: List of scene tags
            - audio_tags: List of audio tags
            - description: Text description of the clip
            - thumbnail_path: Path to thumbnail image (optional)
    
    Returns:
        bool: True if successful
        
    Raises:
        Exception: If save operation fails
        
    Example:
        >>> clip_data = {
        ...     "clip_id": "123e4567-e89b-12d3-a456-426614174000",
        ...     "video_id": "123e4567-e89b-12d3-a456-426614174001",
        ...     "user_id": "123e4567-e89b-12d3-a456-426614174002",
        ...     "storage_path": "/path/to/clip.mp4",
        ...     "start_time_ms": 0,
        ...     "end_time_ms": 5000,
        ...     "objects": ["person", "car"],
        ...     "description": "A person walking near a car"
        ... }
        >>> save_video_clip(clip_data)
        True
    """
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO video_clips (
                clip_id, video_id, user_id, storage_path,
                start_time_ms, end_time_ms,
                objects, actions, scenes, audio_tags,
                description, thumbnail_path
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
            )
        """, (
            clip_data.get("clip_id"),
            clip_data.get("video_id"),
            clip_data.get("user_id"),
            clip_data.get("storage_path"),
            clip_data.get("start_time_ms"),
            clip_data.get("end_time_ms"),
            clip_data.get("objects", []),
            clip_data.get("actions", []),
            clip_data.get("scenes", []),
            clip_data.get("audio_tags", []),
            clip_data.get("description"),
            clip_data.get("thumbnail_path")
        ))
        
        conn.commit()
        return True
    
    except Exception as e:
        conn.rollback()
        print(f"Error saving clip: {e}")
        raise
    finally:
        conn.close()
