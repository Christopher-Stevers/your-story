"""
Cron scheduler for automated video planning.

This module runs periodic jobs to generate video plans for businesses
based on their descriptions stored in the database.
"""
import asyncio
import schedule
import time
import threading
from typing import Dict, List, Optional
from database import get_businesses_by_user, save_video_plan
from planner import generate_video_plan

# Global scheduler thread
_scheduler_thread: Optional[threading.Thread] = None
_scheduler_running = False


def run_cron_planning() -> Dict:
    """
    Run the cron planning job.
    
    This function:
    1. Gets all businesses from the database
    2. For each business, generates a video plan if needed
    3. Saves the plans to the database
    
    Returns:
        Dict with statistics about the run
    """
    from shared.db import get_db_connection
    import psycopg2.extras
    
    print("Starting cron planning job...")
    
    conn = get_db_connection()
    try:
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        
        # Get all businesses (grouped by user_id)
        cursor.execute("""
            SELECT DISTINCT user_id FROM businesses
        """)
        user_ids = [row['user_id'] for row in cursor.fetchall()]
        
        plans_generated = 0
        businesses_processed = 0
        
        for user_id in user_ids:
            businesses = get_businesses_by_user(str(user_id), limit=100)
            
            for business in businesses:
                try:
                    business_id = str(business['business_id'])
                    
                    # Check if there's already a recent plan for this business
                    # (to avoid generating too many plans)
                    cursor.execute("""
                        SELECT COUNT(*) as count FROM video_plans
                        WHERE business_id = %s 
                        AND plan_type = 'cron'
                        AND created_at > NOW() - INTERVAL '7 days'
                    """, (business_id,))
                    recent_plans = cursor.fetchone()['count']
                    
                    # Only generate if no recent plan exists
                    if recent_plans == 0:
                        print(f"Generating plan for business: {business.get('business_name')}")
                        
                        # Generate plan
                        plan_json = generate_video_plan(
                            business_id=business_id,
                            user_id=str(user_id),
                            video_aims=business.get('video_aims')
                        )
                        
                        # Save plan
                        save_video_plan(
                            business_id=business_id,
                            user_id=str(user_id),
                            plan_type='cron',
                            plan_json=plan_json,
                            target_duration_seconds=plan_json.get('target_duration_seconds'),
                            video_count=plan_json.get('video_count'),
                            status='pending'
                        )
                        
                        plans_generated += 1
                    
                    businesses_processed += 1
                
                except Exception as e:
                    print(f"Error processing business {business.get('business_id')}: {e}")
                    continue
        
        print(f"Cron planning job completed: {plans_generated} plans generated, {businesses_processed} businesses processed")
        
        return {
            "plans_generated": plans_generated,
            "businesses_processed": businesses_processed
        }
    
    except Exception as e:
        print(f"Error in cron planning job: {e}")
        raise
    finally:
        conn.close()


def _scheduler_worker():
    """Worker function that runs the scheduler in a background thread."""
    global _scheduler_running
    
    # Schedule the job to run daily at 2 AM
    schedule.every().day.at("02:00").do(run_cron_planning)
    
    # Also run every 6 hours for testing (can be adjusted)
    # schedule.every(6).hours.do(run_cron_planning)
    
    _scheduler_running = True
    
    while _scheduler_running:
        schedule.run_pending()
        time.sleep(60)  # Check every minute


def start_cron_scheduler():
    """Start the cron scheduler in a background thread."""
    global _scheduler_thread, _scheduler_running
    
    if _scheduler_running:
        print("Cron scheduler is already running")
        return
    
    print("Starting cron scheduler...")
    _scheduler_thread = threading.Thread(target=_scheduler_worker, daemon=True)
    _scheduler_thread.start()
    print("Cron scheduler started (runs daily at 2 AM)")


def stop_cron_scheduler():
    """Stop the cron scheduler."""
    global _scheduler_running
    
    if not _scheduler_running:
        return
    
    print("Stopping cron scheduler...")
    _scheduler_running = False
    
    if _scheduler_thread:
        _scheduler_thread.join(timeout=5)
    
    print("Cron scheduler stopped")

