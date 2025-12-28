from fastapi import FastAPI, UploadFile, File, Form, Request, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from contextlib import asynccontextmanager
import json
from typing import Optional
from execute_natural_lang import execute_chat_request as execute_chat_request
from register_tools import (
    register_mcp_tools, 
    close_mcp_connection, 
    get_mcp_client_from_app_state,
    get_mcp_session_id_from_app_state,
    get_tools_from_app_state
)
from shared.utils import load_env
import os

# Load environment variables
load_env()

# MCP server URL (can be overridden by environment variable)
mcp_url = os.getenv("MCP_URL", "http://localhost:8005")

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for FastAPI app.
    Handles startup (registering MCP tools) and shutdown (closing connections).
    """
    # Startup: Register MCP tools
    await register_mcp_tools(app, mcp_url)
    
    yield
    
    # Shutdown: Close MCP connection
    mcp_client = get_mcp_client_from_app_state(app)
    await close_mcp_connection(mcp_client)

# Response models for better API documentation
class ChatRequestResponse(BaseModel):
    """Response model for chat request endpoint"""
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "filename_1": "document1.pdf",
                "content_type_1": "application/pdf",
                "filename_2": "image1.jpg",
                "content_type_2": "image/jpeg",
                "received_string": "Please process these files"
            }
        }
    )
    
    filename_1: str
    content_type_1: Optional[str]
    filename_2: str
    content_type_2: Optional[str]
    received_string: str

app = FastAPI(
    title="Video Editing API",
    description="FastAPI server with MCP integration for handling chat requests and file uploads",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",  # Swagger UI at /docs (default)
    redoc_url="/redoc",
    openapi_url="/openapi.json"  # Explicit OpenAPI JSON endpoint
)

@app.get(
    "/",
    summary="Home endpoint",
    description="Returns a welcome message and server status",
    response_description="Welcome message with server status",
    tags=["default"]
)
async def home():
    """
    Home endpoint that returns a welcome message.
    
    Returns:
        dict: A dictionary containing a welcome message and server status
    """
    return {
        "message": "Video Editing Service",
        "status": "Server is running"
    }

@app.post(
    "/handle-chat-request",
    summary="Handle chat request with file uploads",
    description="""
    Accepts two files, a string parameter, and tools for processing chat requests.
    Calls GPT chat completions API with tools, executes tool calls via MCP server,
    and returns the final conversation result.
    
    **Usage in Swagger UI:**
    1. Click "Try it out"
    2. Click "Choose File" for both file1 and file2
    3. Enter a string in the "some_string" field
    4. Add tools as query parameters (e.g., ?tools=tool1&tools=tool2)
    5. Click "Execute"
    
    **Supported file types:** Any file type (text, images, PDFs, etc.)
    """,
    response_description="Final GPT response after tool execution",
    tags=["default"]
)
async def handle_chat_request(
    request: Request,
    file1: UploadFile = File(
        ..., 
        description="First file to upload (any file type)"
    ),
    file2: UploadFile = File(
        ..., 
        description="Second file to upload (any file type)"
    ),
    some_string: str = Form(
        ..., 
        description="String parameter for the request",
        examples=["Please process these files"]
    )
):
    """
    Handle a chat request with file uploads.
    
    This endpoint accepts two files and a string parameter. It returns
    metadata about the uploaded files including filenames and content types.
    
    **Example Request:**
    - file1: A PDF document
    - file2: An image file
    - some_string: "Process these files"
    
    **Example Response:**
    ```json
    {
        "filename_1": "document1.pdf",
        "content_type_1": "application/pdf",
        "filename_2": "image1.jpg",
        "content_type_2": "image/jpeg",
        "received_string": "Process these files"
    }
    ```
    """
    # Call the execute_natural_lang function which handles GPT API calls and tool execution
    # Use the tools that were registered during the lifetime context (from app.state.tools)
    tools = get_tools_from_app_state(request.app)
    default_output_file_name = "output.mp3"
    print("Received chat request with tools boing:")
    for tool in tools:
        print(tool.get("name"))
    # Extract tool names from tool definitions for the execute_chat_request function
    tool_names = [tool.get("name") for tool in tools if isinstance(tool, dict) and tool.get("name")]
    return await execute_chat_request(request, file1, file2, some_string, tool_names, default_output_file_name)


@app.get(
    "/health",
    summary="Health check endpoint",
    description="Returns the health status of the server",
    response_description="Server health status",
    tags=["default"]
)
async def health():
    """
    Health check endpoint to verify the server is running.
    
    Returns:
        dict: Health status of the server
    """
    return {"status": "healthy"}

@app.get("/openapi.json", include_in_schema=False)
async def get_openapi_json():
    """Get the OpenAPI schema as JSON"""
    return app.openapi()

@app.get("/openapi.yaml", include_in_schema=False)
async def get_openapi_yaml():
    """Get the OpenAPI schema as YAML"""
    import yaml
    openapi_schema = app.openapi()
    yaml_content = yaml.dump(openapi_schema, default_flow_style=False, sort_keys=False)
    from fastapi.responses import Response
    return Response(content=yaml_content, media_type="application/x-yaml")

def export_openapi_schema():
    """Export OpenAPI schema to a file"""
    openapi_schema = app.openapi()
    
    # Export as JSON
    with open("openapi.json", "w") as f:
        json.dump(openapi_schema, f, indent=2)
    print("OpenAPI schema exported to openapi.json")
    
    # Export as YAML if pyyaml is available
    try:
        import yaml
        with open("openapi.yaml", "w") as f:
            yaml.dump(openapi_schema, f, default_flow_style=False, sort_keys=False)
        print("OpenAPI schema exported to openapi.yaml")
    except ImportError:
        print("pyyaml not available, skipping YAML export")

if __name__ == "__main__":
    import uvicorn
    import sys
    
    # Export OpenAPI schema if --export-openapi flag is passed
    if "--export-openapi" in sys.argv:
        export_openapi_schema()
        sys.exit(0)
    
    uvicorn.run(app, host="0.0.0.0", port=5000, reload=True)
