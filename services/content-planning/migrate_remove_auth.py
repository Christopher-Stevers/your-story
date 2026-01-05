"""
Migration script to remove user_id authentication from content-planning service.

This script:
1. Drops existing businesses and video_plans tables
2. Recreates them without user_id columns
3. Updates indexes (removes user_id indexes)
4. Optionally creates a default business record

WARNING: This will delete all existing data in businesses and video_plans tables!
"""
from shared.db import get_db_connection
from shared.utils import load_env
import sys

# Load environment variables
load_env()

def migrate():
    """Run the migration to remove user_id columns."""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        print("Starting migration: Removing user_id authentication...")
        
        # Drop existing tables (this will delete all data)
        print("Dropping existing tables...")
        cursor.execute("DROP TABLE IF EXISTS video_plans CASCADE")
        cursor.execute("DROP TABLE IF EXISTS businesses CASCADE")
        
        # Recreate businesses table without user_id
        print("Creating businesses table without user_id...")
        cursor.execute("""
            CREATE TABLE businesses (
                business_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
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
        
        # Recreate video_plans table without user_id
        print("Creating video_plans table without user_id...")
        cursor.execute("""
            CREATE TABLE video_plans (
                plan_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                business_id UUID NOT NULL,
                plan_type TEXT NOT NULL,  -- 'one_off', 'cron', or 'manual'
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
        
        # Create indexes (without user_id indexes)
        print("Creating indexes...")
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_video_plans_business_id 
            ON video_plans(business_id)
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
        print("Migration completed successfully!")
        print("\nNote: All existing data has been deleted.")
        print("You may want to create a default business record.")
        
    except Exception as e:
        conn.rollback()
        print(f"Error during migration: {e}")
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    print("=" * 60)
    print("WARNING: This migration will DELETE ALL existing data!")
    print("=" * 60)
    response = input("Do you want to continue? (yes/no): ")
    
    if response.lower() != 'yes':
        print("Migration cancelled.")
        sys.exit(0)
    
    migrate()


