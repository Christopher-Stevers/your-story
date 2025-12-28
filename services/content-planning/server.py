"""
Content Planning Service - FastAPI server for generating video plans.

This service can be used for:
1. One-off video plan requests for a business
2. Cron-based automated planning for businesses
"""
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from contextlib import asynccontextmanager
from typing import Optional, List
import uuid
from shared.utils import load_env
from database import (
    init_planning_schema,
    create_or_update_business,
    get_business,
    get_businesses_by_user,
    save_video_plan,
    get_video_plan,
    get_pending_plans,
    update_plan_status
)
from planner import generate_video_plan
from cron_scheduler import start_cron_scheduler, stop_cron_scheduler

# Load environment variables
load_env()

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for FastAPI app."""
    # Startup: Initialize database schema
    init_planning_schema()
    
    # Start cron scheduler
    start_cron_scheduler()
    
    yield
    
    # Shutdown: Stop cron scheduler
    stop_cron_scheduler()

app = FastAPI(
    title="Content Planning API",
    description="Service for generating video plans for businesses",
    version="1.0.0",
    lifespan=lifespan
)

# Request/Response Models
class BusinessCreate(BaseModel):
    """Model for creating/updating a business"""
    business_name: str
    description: str
    business_type: Optional[str] = None
    target_audience: Optional[str] = None
    key_products_services: Optional[List[str]] = None
    brand_values: Optional[List[str]] = None
    video_aims: Optional[str] = None

class BusinessResponse(BaseModel):
    """Response model for business"""
    business_id: str
    user_id: str
    business_name: str
    business_type: Optional[str]
    description: str
    target_audience: Optional[str]
    key_products_services: List[str]
    brand_values: List[str]
    video_aims: Optional[str]

class PlanRequest(BaseModel):
    """Model for requesting a video plan"""
    business_id: str
    video_aims: Optional[str] = None  # Override business aims if provided

class PlanResponse(BaseModel):
    """Response model for video plan"""
    plan_id: str
    business_id: str
    user_id: str
    plan_type: str
    status: str
    plan_json: dict
    target_duration_seconds: Optional[int]
    video_count: Optional[int]

@app.get("/")
async def home():
    """Home endpoint"""
    return {
        "message": "Content Planning Service",
        "status": "running",
        "version": "1.0.0"
    }

@app.get("/health")
async def health():
    """Health check endpoint"""
    return {"status": "healthy"}

@app.post("/businesses", response_model=BusinessResponse)
async def create_business(
    business: BusinessCreate,
    user_id: str
):
    """
    Create a new business record.
    
    This stores the business description and information that will be used
    for generating video plans.
    """
    try:
        business_id = create_or_update_business(
            user_id=user_id,
            business_name=business.business_name,
            description=business.description,
            business_type=business.business_type,
            target_audience=business.target_audience,
            key_products_services=business.key_products_services,
            brand_values=business.brand_values,
            video_aims=business.video_aims
        )
        
        # Fetch and return the created business
        created_business = get_business(business_id, user_id)
        if not created_business:
            raise HTTPException(status_code=500, detail="Failed to retrieve created business")
        
        return BusinessResponse(**created_business)
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error creating business: {str(e)}")

@app.put("/businesses/{business_id}", response_model=BusinessResponse)
async def update_business(
    business_id: str,
    business: BusinessCreate,
    user_id: str
):
    """
    Update an existing business record.
    """
    try:
        create_or_update_business(
            user_id=user_id,
            business_name=business.business_name,
            description=business.description,
            business_type=business.business_type,
            target_audience=business.target_audience,
            key_products_services=business.key_products_services,
            brand_values=business.brand_values,
            video_aims=business.video_aims,
            business_id=business_id
        )
        
        # Fetch and return the updated business
        updated_business = get_business(business_id, user_id)
        if not updated_business:
            raise HTTPException(status_code=404, detail="Business not found")
        
        return BusinessResponse(**updated_business)
    
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error updating business: {str(e)}")

@app.get("/businesses/{business_id}", response_model=BusinessResponse)
async def get_business_endpoint(
    business_id: str,
    user_id: Optional[str] = None
):
    """Get a business by ID"""
    business = get_business(business_id, user_id)
    if not business:
        raise HTTPException(status_code=404, detail="Business not found")
    return BusinessResponse(**business)

@app.get("/businesses", response_model=List[BusinessResponse])
async def list_businesses(
    user_id: str,
    limit: int = 100
):
    """List all businesses for a user"""
    businesses = get_businesses_by_user(user_id, limit)
    return [BusinessResponse(**b) for b in businesses]

@app.post("/plans/generate", response_model=PlanResponse)
async def generate_plan(
    request: PlanRequest,
    user_id: str,
    background_tasks: BackgroundTasks
):
    """
    Generate a one-off video plan for a business.
    
    This endpoint creates a video plan based on the business description
    and optional specific video aims.
    """
    try:
        # Verify business exists and belongs to user
        business = get_business(request.business_id, user_id)
        if not business:
            raise HTTPException(status_code=404, detail="Business not found")
        
        # Generate the plan
        plan_json = generate_video_plan(
            business_id=request.business_id,
            user_id=user_id,
            video_aims=request.video_aims
        )
        
        # Save the plan
        plan_id = save_video_plan(
            business_id=request.business_id,
            user_id=user_id,
            plan_type='one_off',
            plan_json=plan_json,
            target_duration_seconds=plan_json.get('target_duration_seconds'),
            video_count=plan_json.get('video_count'),
            status='pending'
        )
        
        # Fetch and return the plan
        plan = get_video_plan(plan_id, user_id)
        if not plan:
            raise HTTPException(status_code=500, detail="Failed to retrieve created plan")
        
        return PlanResponse(**plan)
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating plan: {str(e)}")

@app.get("/plans/{plan_id}", response_model=PlanResponse)
async def get_plan(
    plan_id: str,
    user_id: Optional[str] = None
):
    """Get a video plan by ID"""
    plan = get_video_plan(plan_id, user_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    return PlanResponse(**plan)

@app.get("/plans", response_model=List[PlanResponse])
async def list_plans(
    user_id: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 100
):
    """List video plans"""
    if status == 'pending':
        plans = get_pending_plans(limit)
        if user_id:
            plans = [p for p in plans if p.get('user_id') == user_id]
    else:
        # For now, just return pending plans
        # Can be extended to filter by status and user_id
        plans = get_pending_plans(limit)
        if user_id:
            plans = [p for p in plans if p.get('user_id') == user_id]
        if status:
            plans = [p for p in plans if p.get('status') == status]
    
    return [PlanResponse(**p) for p in plans]

@app.post("/plans/{plan_id}/approve")
async def approve_plan(
    plan_id: str,
    user_id: str
):
    """Approve a plan for execution"""
    plan = get_video_plan(plan_id, user_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    
    update_plan_status(plan_id, 'approved')
    return {"message": "Plan approved", "plan_id": plan_id}

@app.post("/cron/trigger")
async def trigger_cron_manually():
    """
    Manually trigger the cron job for planning videos.
    
    This is useful for testing or manual execution.
    """
    from cron_scheduler import run_cron_planning
    
    try:
        result = run_cron_planning()
        return {
            "message": "Cron job executed",
            "plans_generated": result.get('plans_generated', 0),
            "businesses_processed": result.get('businesses_processed', 0)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error running cron job: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5003, reload=True)

