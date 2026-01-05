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
from typing import Optional, List, Dict
import uuid
from shared.utils import load_env
from database import (
    init_planning_schema,
    create_or_update_business,
    get_business,
    get_all_businesses,
    save_video_plan,
    get_video_plan,
    get_pending_plans,
    update_plan_status
)
from planner import generate_video_plan
from cron_scheduler import start_cron_scheduler, stop_cron_scheduler, run_cron_planning

# Load environment variables
load_env()

# Helper function for manual planning
def _run_manual_planning(business_id: Optional[str] = None) -> Dict:
    """
    Run manual planning for businesses.
    
    Args:
        business_id: Optional - Only plan for this specific business
        (If not provided, plans for all businesses)
    
    Returns:
        Dict with execution results
    """
    from shared.db import get_db_connection
    import psycopg2.extras
    
    # If specific business_id is provided, plan only for that business
    if business_id:
        # Verify business exists
        business = get_business(business_id)
        if not business:
            raise HTTPException(status_code=404, detail="Business not found")
        
        # Generate plan for this specific business
        plan_json = generate_video_plan(
            business_id=business_id,
            video_aims=business.get('video_aims')
        )
        
        # Save plan
        plan_id = save_video_plan(
            business_id=business_id,
            plan_type='manual',
            plan_json=plan_json,
            target_duration_seconds=plan_json.get('target_duration_seconds'),
            video_count=plan_json.get('video_count'),
            status='pending'
        )
        
        return {
            "message": "Planning job executed for specific business",
            "business_id": business_id,
            "plan_id": plan_id,
            "plans_generated": 1,
            "businesses_processed": 1
        }
    
    # Otherwise, run the full cron job for all businesses
    else:
        result = run_cron_planning()
        return {
            "message": "Planning job executed for all businesses",
            "plans_generated": result.get('plans_generated', 0),
            "businesses_processed": result.get('businesses_processed', 0)
        }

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
    description="""
    Service for generating video plans for businesses.
    
    **Single-Tenant Service**: This service does not require user authentication.
    All endpoints work without user_id parameters.
    
    **Key Features:**
    - Create and manage business records
    - Generate video plans using AI/LLM
    - Manual and automated (cron) planning triggers
    - Plan approval and status management
    """,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",  # Swagger UI at /docs
    redoc_url="/redoc",  # ReDoc at /redoc
    openapi_url="/openapi.json"  # OpenAPI JSON endpoint
)

# Request/Response Models
class BusinessCreate(BaseModel):
    """
    Model for creating/updating a business.
    
    No user_id required - this is a single-tenant service.
    """
    business_name: str
    description: str
    business_type: Optional[str] = None
    target_audience: Optional[str] = None
    key_products_services: Optional[List[str]] = None
    brand_values: Optional[List[str]] = None
    video_aims: Optional[str] = None

class BusinessResponse(BaseModel):
    """
    Response model for business.
    
    Note: user_id is not included - this is a single-tenant service.
    """
    business_id: str
    business_name: str
    business_type: Optional[str]
    description: str
    target_audience: Optional[str]
    key_products_services: List[str]
    brand_values: List[str]
    video_aims: Optional[str]

class PlanRequest(BaseModel):
    """
    Model for requesting a video plan.
    
    No user_id required - this is a single-tenant service.
    """
    business_id: str
    video_aims: Optional[str] = None  # Override business aims if provided

class PlanResponse(BaseModel):
    """
    Response model for video plan.
    
    Note: user_id is not included - this is a single-tenant service.
    """
    plan_id: str
    business_id: str
    plan_type: str
    status: str
    plan_json: dict
    target_duration_seconds: Optional[int]
    video_count: Optional[int]

@app.get(
    "/",
    tags=["default"],
    summary="Home endpoint",
    description="Returns service information and status"
)
async def home():
    """Home endpoint"""
    return {
        "message": "Content Planning Service",
        "status": "running",
        "version": "1.0.0",
        "docs": "/docs",
        "redoc": "/redoc"
    }

@app.get(
    "/health",
    tags=["default"],
    summary="Health check endpoint",
    description="Returns the health status of the server"
)
async def health():
    """Health check endpoint"""
    return {"status": "healthy"}

@app.post(
    "/businesses",
    response_model=BusinessResponse,
    tags=["businesses"],
    summary="Create a new business",
    description="""
    Create a new business record that will be used for generating video plans.
    
    **Note**: No user_id or authentication required. This is a single-tenant service.
    """
)
async def create_business(
    business: BusinessCreate
):
    """
    Create a new business record.
    
    This stores the business description and information that will be used
    for generating video plans.
    """
    try:
        business_id = create_or_update_business(
            business_name=business.business_name,
            description=business.description,
            business_type=business.business_type,
            target_audience=business.target_audience,
            key_products_services=business.key_products_services,
            brand_values=business.brand_values,
            video_aims=business.video_aims
        )
        
        # Fetch and return the created business
        created_business = get_business(business_id)
        if not created_business:
            raise HTTPException(status_code=500, detail="Failed to retrieve created business")
        
        return BusinessResponse(**created_business)
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error creating business: {str(e)}")

@app.put(
    "/businesses/{business_id}",
    response_model=BusinessResponse,
    tags=["businesses"],
    summary="Update a business",
    description="""
    Update an existing business record.
    
    **Note**: No user_id or authentication required.
    """
)
async def update_business(
    business_id: str,
    business: BusinessCreate
):
    """
    Update an existing business record.
    """
    try:
        create_or_update_business(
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
        updated_business = get_business(business_id)
        if not updated_business:
            raise HTTPException(status_code=404, detail="Business not found")
        
        return BusinessResponse(**updated_business)
    
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error updating business: {str(e)}")

@app.get(
    "/businesses/{business_id}",
    response_model=BusinessResponse,
    tags=["businesses"],
    summary="Get a business by ID",
    description="""
    Retrieve a business record by its ID.
    
    **Note**: No user_id or authentication required.
    """
)
async def get_business_endpoint(
    business_id: str
):
    """Get a business by ID"""
    business = get_business(business_id)
    if not business:
        raise HTTPException(status_code=404, detail="Business not found")
    return BusinessResponse(**business)

@app.get(
    "/businesses",
    response_model=List[BusinessResponse],
    tags=["businesses"],
    summary="List businesses",
    description="""
    List all businesses in the system.
    
    **Query Parameters:**
    - `limit`: Maximum number of results to return (default: 100)
    
    **Note**: No user_id or authentication required. Returns all businesses.
    """
)
async def list_businesses(
    limit: int = 100
):
    """List all businesses"""
    businesses = get_all_businesses(limit)
    return [BusinessResponse(**b) for b in businesses]

@app.post(
    "/plans/generate",
    response_model=PlanResponse,
    tags=["plans"],
    summary="Generate a video plan",
    description="""
    Generate a one-off video plan for a specific business.
    
    This endpoint creates a video plan based on the business description
    and optional specific video aims using AI/LLM.
    
    **Request Body:**
    - `business_id`: UUID of the business to create a plan for
    - `video_aims`: Optional - Override business video aims if provided
    
    **Note**: No user_id or authentication required.
    """
)
async def generate_plan(
    request: PlanRequest,
    background_tasks: BackgroundTasks
):
    """
    Generate a one-off video plan for a business.
    
    This endpoint creates a video plan based on the business description
    and optional specific video aims. No user_id required.
    """
    try:
        # Verify business exists
        business = get_business(request.business_id)
        if not business:
            raise HTTPException(status_code=404, detail="Business not found")
        
        # Generate the plan
        plan_json = generate_video_plan(
            business_id=request.business_id,
            video_aims=request.video_aims
        )
        
        # Save the plan
        plan_id = save_video_plan(
            business_id=request.business_id,
            plan_type='one_off',
            plan_json=plan_json,
            target_duration_seconds=plan_json.get('target_duration_seconds'),
            video_count=plan_json.get('video_count'),
            status='pending'
        )
        
        # Fetch and return the plan
        plan = get_video_plan(plan_id)
        if not plan:
            raise HTTPException(status_code=500, detail="Failed to retrieve created plan")
        
        return PlanResponse(**plan)
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating plan: {str(e)}")

@app.get(
    "/plans/{plan_id}",
    response_model=PlanResponse,
    tags=["plans"],
    summary="Get a video plan by ID",
    description="""
    Retrieve a video plan by its ID.
    
    **Note**: No user_id or authentication required.
    """
)
async def get_plan(
    plan_id: str
):
    """Get a video plan by ID"""
    plan = get_video_plan(plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    return PlanResponse(**plan)

@app.get(
    "/plans",
    response_model=List[PlanResponse],
    tags=["plans"],
    summary="List video plans",
    description="""
    List video plans, optionally filtered by status.
    
    **Query Parameters:**
    - `status`: Optional - Filter plans by status ('pending', 'approved', 'executing', 'completed', 'failed')
    - `limit`: Maximum number of results to return (default: 100)
    
    **Note**: No user_id or authentication required. Returns all plans in the system.
    """
)
async def list_plans(
    status: Optional[str] = None,
    limit: int = 100
):
    """List video plans"""
    if status == 'pending':
        plans = get_pending_plans(limit)
    else:
        # For now, just return pending plans
        # Can be extended to filter by status
        plans = get_pending_plans(limit)
        if status:
            plans = [p for p in plans if p.get('status') == status]
    
    return [PlanResponse(**p) for p in plans]

@app.post(
    "/plans/{plan_id}/approve",
    tags=["plans"],
    summary="Approve a plan",
    description="""
    Approve a video plan for execution.
    
    Changes the plan status from 'pending' to 'approved'.
    
    **Note**: No user_id or authentication required.
    """
)
async def approve_plan(
    plan_id: str
):
    """Approve a plan for execution"""
    plan = get_video_plan(plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    
    update_plan_status(plan_id, 'approved')
    return {"message": "Plan approved", "plan_id": plan_id}

@app.get(
    "/plan/trigger",
    tags=["planning"],
    summary="Manually trigger video planning (GET)",
    description="""
    Manually trigger video planning on demand.
    
    This endpoint allows you to trigger the planning process manually,
    similar to what the cron job does, but when you want it.
    
    **Query Parameters:**
    - `business_id`: Optional - Only plan for this specific business
      - If provided: Generates a plan for the specified business
      - If not provided: Plans for all businesses in the system
    
    **Examples:**
    - `GET /plan/trigger?business_id=123` - Plan for a specific business
    - `GET /plan/trigger` - Plan for all businesses
    
    **Note**: No user_id or authentication required.
    """
)
@app.post(
    "/plan/trigger",
    tags=["planning"],
    summary="Manually trigger video planning (POST)",
    description="""
    Manually trigger video planning on demand (POST version).
    
    Same functionality as GET /plan/trigger, but accepts POST requests.
    
    **Query Parameters:**
    - `business_id`: Optional - Only plan for this specific business
    
    **Note**: No user_id or authentication required.
    """
)
async def trigger_planning_manually(
    business_id: Optional[str] = None
):
    """
    Manually trigger video planning on demand.
    
    This endpoint allows you to trigger the planning process manually,
    similar to what the cron job does, but when you want it.
    
    Query Parameters:
        business_id: Optional - Only plan for this specific business
        (If not provided, plans for all businesses)
    
    Examples:
        GET /plan/trigger?business_id=123
        GET /plan/trigger  (plans for all businesses)
    
    Returns:
        Dict with execution results including plans_generated and businesses_processed
    """
    try:
        return _run_manual_planning(business_id=business_id)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error running planning job: {str(e)}")

@app.post(
    "/cron/trigger",
    tags=["planning"],
    summary="Manually trigger cron planning job",
    description="""
    Manually trigger the cron job for planning videos.
    
    This endpoint runs the same planning logic as the automated cron job,
    but allows you to trigger it on demand. This is an alias for POST /plan/trigger.
    
    **Query Parameters:**
    - `business_id`: Optional - Only plan for this specific business
      - If provided: Generates a plan for the specified business
      - If not provided: Plans for all businesses in the system
    
    **Note**: No user_id or authentication required. This endpoint is equivalent to POST /plan/trigger.
    """
)
async def trigger_cron_manually(
    business_id: Optional[str] = None,
    background_tasks: BackgroundTasks = None
):
    """
    Manually trigger the cron job for planning videos.
    
    This endpoint runs the same planning logic as the automated cron job,
    but allows you to trigger it on demand. This is an alias for /plan/trigger.
    
    Query Parameters:
        business_id: Optional - Only plan for this specific business
        background_tasks: FastAPI background tasks (automatically injected, unused)
    
    Returns:
        Dict with execution results
    """
    try:
        return _run_manual_planning(business_id=business_id)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error running planning job: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5003, reload=True)

