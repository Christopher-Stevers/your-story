from fastapi import FastAPI
from contextlib import asynccontextmanager
import httpx

mcp_client = None
mcp_url = "http://localhost:8005"

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Starting MCP server connection...")
    # Startup: Connect to MCP server
    global mcp_client
    print("Starting MCP server connection 1...")
    try:
        httpx_client = httpx.AsyncClient(base_url=mcp_url)
        print("MCP client created")
        # Test connection
        print(f"Attempting to connect to {mcp_url}/...")
        response = await httpx_client.get("/")
        print("MCP server response: ", response)
        print(f"MCP server response status: {response.status_code}")
        print(f"MCP server response text: {response.text[:200]}")
        
        print(f"Attempting to get tools from {mcp_url}/tools...")
        tools = await httpx_client.get("/tools")
        print("Your tools are: ", tools)
        print(f"Tools response status: {tools.status_code}")
        print(f"Successfully connected to MCP server at {mcp_url}")
        app.state.mcp_client = httpx_client

    except httpx.ConnectError as e:
        print(f"Connection Error: Could not connect to MCP server at {mcp_url}")
        print(f"Error details: {e}")
        print("Make sure the MCP server is running on port 6000")
        httpx_client = None
        app.state.mcp_client = None
    except httpx.TimeoutException as e:
        print(f"Timeout Error: MCP server at {mcp_url} did not respond in time")
        print(f"Error details: {e}")
        httpx_client = None
        app.state.mcp_client = None
    except Exception as e:
        print(f"Warning: Could not connect to MCP server at {mcp_url}: {e}")
        print(f"Exception type: {type(e).__name__}")
        import traceback
        traceback.print_exc()
        httpx_client = None
        app.state.mcp_client = None
    
    yield
    
    # Shutdown: Close MCP connection
    if httpx_client:
        await httpx_client.aclose()
        print("MCP client connection closed")

app = FastAPI(lifespan=lifespan)

@app.get("/")
async def home():
    return {
        "message": "Hello, World!",
        "status": "Server is running"
    }

@app.get("/health")
async def health():
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5000, reload=True)

