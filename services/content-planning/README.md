# Content Planning Service

This service generates video plans for businesses based on their descriptions and needs. It can be used for one-off requests or run as a cron job for automated planning.

## Features

- **One-off Planning**: Generate video plans on-demand for specific businesses
- **Cron-based Planning**: Automatically generate plans for all businesses on a schedule
- **Iterative Planning**: Uses LLM to iteratively refine plans based on business needs
- **Explicit Plans**: Creates detailed, executable plans for the video-editing service

## API Endpoints

### Business Management

- `POST /businesses` - Create a new business
- `PUT /businesses/{business_id}` - Update a business
- `GET /businesses/{business_id}` - Get a business by ID
- `GET /businesses` - List all businesses for a user

### Video Planning

- `POST /plans/generate` - Generate a one-off video plan
- `GET /plans/{plan_id}` - Get a video plan by ID
- `GET /plans` - List video plans
- `POST /plans/{plan_id}/approve` - Approve a plan for execution

### Cron Management

- `POST /cron/trigger` - Manually trigger the cron job

## Usage

### Starting the Service

```bash
cd services/content-planning
uvicorn server:app --host 0.0.0.0 --port 5003 --reload
```

### Creating a Business

```bash
curl -X POST "http://localhost:5002/businesses?user_id=YOUR_USER_ID" \
  -H "Content-Type: application/json" \
  -d '{
    "business_name": "Joe'\''s Coffee Shop",
    "description": "A cozy neighborhood coffee shop specializing in artisanal coffee and pastries. We focus on community, quality, and sustainability.",
    "business_type": "Retail/Food Service",
    "target_audience": "Local residents, coffee enthusiasts, remote workers",
    "key_products_services": ["Coffee", "Pastries", "Breakfast items"],
    "brand_values": ["Community", "Quality", "Sustainability"],
    "video_aims": "Create engaging social media content to attract new customers"
  }'
```

### Generating a Plan

```bash
curl -X POST "http://localhost:5002/plans/generate?user_id=YOUR_USER_ID" \
  -H "Content-Type: application/json" \
  -d '{
    "business_id": "BUSINESS_ID",
    "video_aims": "Optional specific aims (overrides business aims)"
  }'
```

## Plan Structure

The generated plan is a JSON structure that includes:

- **Overview**: Brief description of the plan
- **Target Duration**: Total target duration in seconds
- **Video Count**: Number of videos to create
- **Videos**: Array of video specifications, each containing:
  - Purpose and content description
  - Required clips with detailed requirements
  - Explicit editing instructions:
    - Video combining operations
    - Audio modifications
    - Transitions
    - Audio splicing/overlaying

## Database Schema

The service extends the base database schema with:

- **businesses**: Stores business information and descriptions
- **video_plans**: Stores generated video plans with JSON structure

## Cron Scheduling

The cron scheduler runs daily at 2 AM to generate plans for all businesses that don't have recent plans (within 7 days). This can be manually triggered via the `/cron/trigger` endpoint.

## Environment Variables

- `OPENAI_API_KEY`: Required for LLM-based planning
- `POSTGRES_HOST`: Database host (default: localhost)
- `POSTGRES_PORT`: Database port (default: 5432)
- `POSTGRES_DB`: Database name (default: content_indexing)
- `POSTGRES_USER`: Database user (default: postgres)
- `POSTGRES_PASSWORD`: Database password (default: postgres)

