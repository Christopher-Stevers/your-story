"""
Database functions for content planning service.

Extends the base database schema with businesses and video_plans tables.
"""
from psycopg2.extras import RealDictCursor
from shared.db import get_db_connection, init_db as init_base_db
from typing import Optional, Dict, List
import uuid


def init_planning_schema():
    """
    Initialize database schema for content planning.
    
    Creates the following tables if they don't exist:
    - businesses: Stores business information and descriptions
    - video_plans: Stores generated video plans
    
    Also creates indexes for efficient querying.
    """
    # First initialize base schema (videos, video_clips)
    init_base_db()
    
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        # Create businesses table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS businesses (
                business_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                user_id UUID NOT NULL,
                business_name TEXT NOT NULL,
                business_type TEXT,
                description TEXT NOT NULL,
                target_audience TEXT,
                key_products_services TEXT[] DEFAULT '{}',
                brand_values TEXT[] DEFAULT '{}',
                video_aims TEXT,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)
        
        # Create video_plans table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS video_plans (
                plan_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                business_id UUID NOT NULL,
                user_id UUID NOT NULL,
                plan_type TEXT NOT NULL,  -- 'one_off' or 'cron'
                status TEXT NOT NULL DEFAULT 'pending',  -- 'pending', 'approved', 'executing', 'completed', 'failed'
                
                -- Plan content (JSON structure)
                plan_json JSONB NOT NULL,
                
                -- Plan metadata
                target_duration_seconds INT,
                video_count INT,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                executed_at TIMESTAMPTZ,
                
                FOREIGN KEY (business_id) REFERENCES businesses(business_id)
            )
        """)
        
        # Create indexes
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_businesses_user_id 
            ON businesses(user_id)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_video_plans_business_id 
            ON video_plans(business_id)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_video_plans_user_id 
            ON video_plans(user_id)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_video_plans_status 
            ON video_plans(status)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_video_plans_plan_json 
            ON video_plans USING GIN(plan_json)
        """)
        
        conn.commit()
        print("Content planning database schema initialized successfully")
    
    except Exception as e:
        conn.rollback()
        print(f"Error initializing planning schema: {e}")
        raise
    finally:
        conn.close()


def create_or_update_business(
    user_id: str,
    business_name: str,
    description: str,
    business_type: Optional[str] = None,
    target_audience: Optional[str] = None,
    key_products_services: Optional[List[str]] = None,
    brand_values: Optional[List[str]] = None,
    video_aims: Optional[str] = None,
    business_id: Optional[str] = None
) -> str:
    """
    Create or update a business record.
    
    Args:
        user_id: UUID of the user
        business_name: Name of the business
        description: Deep description of the business
        business_type: Type of business (optional)
        target_audience: Target audience description (optional)
        key_products_services: List of key products/services (optional)
        brand_values: List of brand values (optional)
        video_aims: Video aims/goals (optional)
        business_id: UUID of existing business to update (optional)
    
    Returns:
        str: UUID of the business record
    """
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        if business_id:
            # Update existing business
            cursor.execute("""
                UPDATE businesses 
                SET business_name = %s,
                    business_type = %s,
                    description = %s,
                    target_audience = %s,
                    key_products_services = %s,
                    brand_values = %s,
                    video_aims = %s,
                    updated_at = NOW()
                WHERE business_id = %s AND user_id = %s
                RETURNING business_id
            """, (
                business_name,
                business_type,
                description,
                target_audience,
                key_products_services or [],
                brand_values or [],
                video_aims,
                uuid.UUID(business_id),
                uuid.UUID(user_id)
            ))
            result = cursor.fetchone()
            if not result:
                raise ValueError(f"Business {business_id} not found or access denied")
            business_id = str(result[0])
        else:
            # Create new business
            cursor.execute("""
                INSERT INTO businesses (
                    user_id, business_name, business_type, description,
                    target_audience, key_products_services, brand_values, video_aims
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING business_id
            """, (
                uuid.UUID(user_id),
                business_name,
                business_type,
                description,
                target_audience,
                key_products_services or [],
                brand_values or [],
                video_aims
            ))
            business_id = str(cursor.fetchone()[0])
        
        conn.commit()
        return business_id
    
    except Exception as e:
        conn.rollback()
        print(f"Error creating/updating business: {e}")
        raise
    finally:
        conn.close()


def get_business(business_id: str, user_id: Optional[str] = None) -> Optional[Dict]:
    """
    Get a business record by ID.
    
    Args:
        business_id: UUID of the business
        user_id: Optional user ID to verify ownership
    
    Returns:
        Dict with business data or None if not found
    """
    conn = get_db_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        if user_id:
            cursor.execute("""
                SELECT * FROM businesses 
                WHERE business_id = %s AND user_id = %s
            """, (uuid.UUID(business_id), uuid.UUID(user_id)))
        else:
            cursor.execute("""
                SELECT * FROM businesses 
                WHERE business_id = %s
            """, (uuid.UUID(business_id),))
        
        result = cursor.fetchone()
        if result:
            business = dict(result)
            # Convert UUID to string
            if 'business_id' in business:
                business['business_id'] = str(business['business_id'])
            if 'user_id' in business:
                business['user_id'] = str(business['user_id'])
            return business
        return None
    
    except Exception as e:
        print(f"Error getting business: {e}")
        raise
    finally:
        conn.close()


def get_businesses_by_user(user_id: str, limit: int = 100) -> List[Dict]:
    """
    Get all businesses for a user.
    
    Args:
        user_id: UUID of the user
        limit: Maximum number of results
    
    Returns:
        List of business dictionaries
    """
    conn = get_db_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        cursor.execute("""
            SELECT * FROM businesses 
            WHERE user_id = %s 
            ORDER BY updated_at DESC 
            LIMIT %s
        """, (uuid.UUID(user_id), limit))
        
        businesses = [dict(row) for row in cursor.fetchall()]
        # Convert UUIDs to strings
        for business in businesses:
            if 'business_id' in business:
                business['business_id'] = str(business['business_id'])
            if 'user_id' in business:
                business['user_id'] = str(business['user_id'])
        return businesses
    
    except Exception as e:
        print(f"Error getting businesses: {e}")
        raise
    finally:
        conn.close()


def save_video_plan(
    business_id: str,
    user_id: str,
    plan_type: str,
    plan_json: Dict,
    target_duration_seconds: Optional[int] = None,
    video_count: Optional[int] = None,
    status: str = 'pending'
) -> str:
    """
    Save a video plan to the database.
    
    Args:
        business_id: UUID of the business
        user_id: UUID of the user
        plan_type: Type of plan ('one_off' or 'cron')
        plan_json: JSON structure containing the plan details
        target_duration_seconds: Target duration in seconds (optional)
        video_count: Number of videos in plan (optional)
        status: Status of the plan (default: 'pending')
    
    Returns:
        str: UUID of the plan record
    """
    import json
    
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO video_plans (
                business_id, user_id, plan_type, status,
                plan_json, target_duration_seconds, video_count
            ) VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING plan_id
        """, (
            uuid.UUID(business_id),
            uuid.UUID(user_id),
            plan_type,
            status,
            json.dumps(plan_json),
            target_duration_seconds,
            video_count
        ))
        
        plan_id = str(cursor.fetchone()[0])
        conn.commit()
        return plan_id
    
    except Exception as e:
        conn.rollback()
        print(f"Error saving video plan: {e}")
        raise
    finally:
        conn.close()


def get_video_plan(plan_id: str, user_id: Optional[str] = None) -> Optional[Dict]:
    """
    Get a video plan by ID.
    
    Args:
        plan_id: UUID of the plan
        user_id: Optional user ID to verify ownership
    
    Returns:
        Dict with plan data or None if not found
    """
    import json
    
    conn = get_db_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        if user_id:
            cursor.execute("""
                SELECT * FROM video_plans 
                WHERE plan_id = %s AND user_id = %s
            """, (uuid.UUID(plan_id), uuid.UUID(user_id)))
        else:
            cursor.execute("""
                SELECT * FROM video_plans 
                WHERE plan_id = %s
            """, (uuid.UUID(plan_id),))
        
        result = cursor.fetchone()
        if result:
            plan = dict(result)
            # Convert UUIDs to strings
            if 'plan_id' in plan:
                plan['plan_id'] = str(plan['plan_id'])
            if 'business_id' in plan:
                plan['business_id'] = str(plan['business_id'])
            if 'user_id' in plan:
                plan['user_id'] = str(plan['user_id'])
            # Parse JSONB field
            if isinstance(plan.get('plan_json'), str):
                plan['plan_json'] = json.loads(plan['plan_json'])
            return plan
        return None
    
    except Exception as e:
        print(f"Error getting video plan: {e}")
        raise
    finally:
        conn.close()


def get_pending_plans(limit: int = 100) -> List[Dict]:
    """
    Get all pending video plans.
    
    Args:
        limit: Maximum number of results
    
    Returns:
        List of plan dictionaries
    """
    import json
    
    conn = get_db_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        cursor.execute("""
            SELECT * FROM video_plans 
            WHERE status = 'pending'
            ORDER BY created_at ASC 
            LIMIT %s
        """, (limit,))
        
        plans = [dict(row) for row in cursor.fetchall()]
        # Convert UUIDs to strings and parse JSONB fields
        for plan in plans:
            if 'plan_id' in plan:
                plan['plan_id'] = str(plan['plan_id'])
            if 'business_id' in plan:
                plan['business_id'] = str(plan['business_id'])
            if 'user_id' in plan:
                plan['user_id'] = str(plan['user_id'])
            if isinstance(plan.get('plan_json'), str):
                plan['plan_json'] = json.loads(plan['plan_json'])
        return plans
    
    except Exception as e:
        print(f"Error getting pending plans: {e}")
        raise
    finally:
        conn.close()


def update_plan_status(plan_id: str, status: str) -> bool:
    """
    Update the status of a video plan.
    
    Args:
        plan_id: UUID of the plan
        status: New status ('pending', 'approved', 'executing', 'completed', 'failed')
    
    Returns:
        bool: True if successful
    """
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        executed_at = None
        if status == 'completed':
            executed_at = 'NOW()'
        
        if executed_at:
            cursor.execute("""
                UPDATE video_plans 
                SET status = %s, updated_at = NOW(), executed_at = NOW()
                WHERE plan_id = %s
            """, (status, uuid.UUID(plan_id)))
        else:
            cursor.execute("""
                UPDATE video_plans 
                SET status = %s, updated_at = NOW()
                WHERE plan_id = %s
            """, (status, uuid.UUID(plan_id)))
        
        conn.commit()
        return cursor.rowcount > 0
    
    except Exception as e:
        conn.rollback()
        print(f"Error updating plan status: {e}")
        raise
    finally:
        conn.close()

