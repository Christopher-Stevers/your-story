"""
Database client for content-indexing service.

This module provides database operations using the shared database connection.
"""
from shared.db import get_db_connection
from typing import Optional, Dict, Any
import uuid


def save_video(video_data: dict) -> bool:
    """
    Save a video record to the database.
    
    Args:
        video_data: Dictionary containing video information with keys:
            - video_id: UUID of the video
            - user_id: UUID of the user
            - original_filename: Original filename
            - storage_path: Path to the video file
            - file_size: File size in bytes
            - duration_seconds: Duration in seconds
    
    Returns:
        bool: True if successful
    
    Raises:
        Exception: If save operation fails
    """
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO videos (
                video_id, user_id, original_filename, storage_path,
                file_size, duration_seconds
            ) VALUES (
                %s, %s, %s, %s, %s, %s
            )
        """, (
            video_data.get("video_id"),
            video_data.get("user_id"),
            video_data.get("original_filename"),
            video_data.get("storage_path"),
            video_data.get("file_size"),
            video_data.get("duration_seconds")
        ))
        
        conn.commit()
        return True
    
    except Exception as e:
        conn.rollback()
        print(f"Error saving video: {e}")
        raise
    finally:
        conn.close()


def get_clips(
    video_id: Optional[str] = None,
    user_id: Optional[str] = None,
    objects: Optional[list] = None,
    actions: Optional[list] = None,
    scenes: Optional[list] = None,
    audio_tags: Optional[list] = None,
    description_search: Optional[str] = None,
    min_duration_ms: Optional[int] = None,
    max_duration_ms: Optional[int] = None,
    limit: int = 100
) -> Dict[str, Any]:
    """
    Query video clips with optional filtering.
    
    Args:
        video_id: Filter by video ID
        user_id: Filter by user ID
        objects: Filter by objects (array containment)
        actions: Filter by actions (array containment)
        scenes: Filter by scenes (array containment)
        audio_tags: Filter by audio tags (array containment)
        description_search: Full-text search on description
        min_duration_ms: Minimum duration in milliseconds
        max_duration_ms: Maximum duration in milliseconds
        limit: Maximum number of results
    
    Returns:
        Dictionary with 'clips' list and 'count' integer
    """
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        query = "SELECT * FROM video_clips WHERE 1=1"
        params = []
        
        if video_id:
            query += " AND video_id = %s"
            params.append(video_id)
        
        if user_id:
            query += " AND user_id = %s"
            params.append(user_id)
        
        if objects:
            for obj in objects:
                query += " AND %s = ANY(objects)"
                params.append(obj)
        
        if actions:
            for action in actions:
                query += " AND %s = ANY(actions)"
                params.append(action)
        
        if scenes:
            for scene in scenes:
                query += " AND %s = ANY(scenes)"
                params.append(scene)
        
        if audio_tags:
            for tag in audio_tags:
                query += " AND %s = ANY(audio_tags)"
                params.append(tag)
        
        if description_search:
            query += " AND description ILIKE %s"
            params.append(f"%{description_search}%")
        
        if min_duration_ms is not None:
            query += " AND duration_ms >= %s"
            params.append(min_duration_ms)
        
        if max_duration_ms is not None:
            query += " AND duration_ms <= %s"
            params.append(max_duration_ms)
        
        query += " ORDER BY created_at DESC LIMIT %s"
        params.append(limit)
        
        cursor.execute(query, params)
        columns = [desc[0] for desc in cursor.description]
        results = [dict(zip(columns, row)) for row in cursor.fetchall()]
        
        return {"clips": results, "count": len(results)}
    
    except Exception as e:
        print(f"Error fetching clips: {e}")
        raise
    finally:
        conn.close()


def save_image(image_data: dict) -> bool:
    """
    Save an image record to the database.
    
    Args:
        image_data: Dictionary containing image information with keys:
            - image_id: UUID of the image
            - user_id: UUID of the user
            - original_filename: Original filename
            - storage_path: Path to the image file
            - file_size: File size in bytes
            - width: Image width in pixels
            - height: Image height in pixels
    
    Returns:
        bool: True if successful
    
    Raises:
        Exception: If save operation fails
    """
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO images (
                image_id, user_id, original_filename, storage_path,
                file_size, width, height
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s
            )
        """, (
            image_data.get("image_id"),
            image_data.get("user_id"),
            image_data.get("original_filename"),
            image_data.get("storage_path"),
            image_data.get("file_size"),
            image_data.get("width"),
            image_data.get("height")
        ))
        
        conn.commit()
        return True
    
    except Exception as e:
        conn.rollback()
        print(f"Error saving image: {e}")
        raise
    finally:
        conn.close()


def save_image_clip(clip_data: dict) -> bool:
    """
    Save a processed image clip to the database.
    
    Args:
        clip_data: Dictionary containing clip information with keys:
            - clip_id: UUID of the clip
            - image_id: UUID of the parent image
            - user_id: UUID of the user
            - storage_path: Path to the image file
            - objects: List of detected objects
            - actions: List of detected actions
            - scenes: List of scene tags
            - audio_tags: List of audio tags
            - description: Text description of the image
            - thumbnail_path: Path to thumbnail image (optional)
    
    Returns:
        bool: True if successful
    
    Raises:
        Exception: If save operation fails
    """
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO image_clips (
                clip_id, image_id, user_id, storage_path,
                objects, actions, scenes, audio_tags,
                description, thumbnail_path
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
            )
        """, (
            clip_data.get("clip_id"),
            clip_data.get("image_id"),
            clip_data.get("user_id"),
            clip_data.get("storage_path"),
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
        print(f"Error saving image clip: {e}")
        raise
    finally:
        conn.close()


def get_image_clips(
    image_id: Optional[str] = None,
    user_id: Optional[str] = None,
    objects: Optional[list] = None,
    actions: Optional[list] = None,
    scenes: Optional[list] = None,
    audio_tags: Optional[list] = None,
    description_search: Optional[str] = None,
    limit: int = 100
) -> Dict[str, Any]:
    """
    Query image clips with optional filtering.
    
    Args:
        image_id: Filter by image ID
        user_id: Filter by user ID
        objects: Filter by objects (array containment)
        actions: Filter by actions (array containment)
        scenes: Filter by scenes (array containment)
        audio_tags: Filter by audio tags (array containment)
        description_search: Full-text search on description
        limit: Maximum number of results
    
    Returns:
        Dictionary with 'clips' list and 'count' integer
    """
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        query = "SELECT * FROM image_clips WHERE 1=1"
        params = []
        
        if image_id:
            query += " AND image_id = %s"
            params.append(image_id)
        
        if user_id:
            query += " AND user_id = %s"
            params.append(user_id)
        
        if objects:
            for obj in objects:
                query += " AND %s = ANY(objects)"
                params.append(obj)
        
        if actions:
            for action in actions:
                query += " AND %s = ANY(actions)"
                params.append(action)
        
        if scenes:
            for scene in scenes:
                query += " AND %s = ANY(scenes)"
                params.append(scene)
        
        if audio_tags:
            for tag in audio_tags:
                query += " AND %s = ANY(audio_tags)"
                params.append(tag)
        
        if description_search:
            query += " AND description ILIKE %s"
            params.append(f"%{description_search}%")
        
        query += " ORDER BY created_at DESC LIMIT %s"
        params.append(limit)
        
        cursor.execute(query, params)
        columns = [desc[0] for desc in cursor.description]
        results = [dict(zip(columns, row)) for row in cursor.fetchall()]
        
        return {"clips": results, "count": len(results)}
    
    except Exception as e:
        print(f"Error fetching image clips: {e}")
        raise
    finally:
        conn.close()
