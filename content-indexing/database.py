"""
Database models and connection management for content indexing.
"""
import psycopg2
from psycopg2.extras import RealDictCursor
from pathlib import Path
import os
from dotenv import load_dotenv

# Load .env from root directory
root_dir = Path(__file__).parent.parent
load_dotenv(root_dir / '.env')

# Database configuration
DB_HOST = os.getenv("POSTGRES_HOST", "localhost")
DB_PORT = os.getenv("POSTGRES_PORT", "5432")
DB_NAME = os.getenv("POSTGRES_DB", "content_indexing")
DB_USER = os.getenv("POSTGRES_USER", "postgres")
DB_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")

def get_db_connection():
    """Get a database connection"""
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD
    )

def init_db():
    """Initialize database schema"""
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
        clip_data: Dictionary containing clip information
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

