"""
Module for registering MCP tools from an MCP server.

This module provides functions to:
- Connect to an MCP server
- Fetch available tools
- Store tools in FastAPI app state
"""
import httpx
import json
from typing import Optional, List, Dict, Any
from fastapi import FastAPI
import os
from shared.utils import load_env

# Load environment variables
load_env()

# Default MCP server URL (can be overridden by environment variable)
DEFAULT_MCP_URL = os.getenv("MCP_URL", "http://localhost:8005")

# MCP Accept header for JSON-RPC 2.0
MCP_ACCEPT_HEADER = "application/json, text/event-stream"


async def connect_to_mcp_server(mcp_url: str = DEFAULT_MCP_URL) -> Optional[tuple[httpx.AsyncClient, str]]:
    """
    Connect to the MCP server, initialize session, and return client with session ID.
    
    Args:
        mcp_url: The URL of the MCP server (default: http://localhost:8005)
        
    Returns:
        Tuple of (httpx.AsyncClient, session_id) if connection successful, None otherwise
    """
    try:
        httpx_client = httpx.AsyncClient(base_url=mcp_url, timeout=30.0)
        
        # Step 1: Initialize session
        init_response = await httpx_client.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {
                        "name": "my-story-api",
                        "version": "1.0.0"
                    }
                },
                "id": 1
            },
            headers={"Accept": MCP_ACCEPT_HEADER}
        )
        
        if init_response.status_code != 200:
            print(f"Failed to initialize MCP session: HTTP {init_response.status_code}")
            await httpx_client.aclose()
            return None
        
        # Get session ID from response header
        session_id = init_response.headers.get("mcp-session-id") or init_response.headers.get("Mcp-Session-Id")
        if not session_id:
            print("Failed to get session ID from MCP server response")
            await httpx_client.aclose()
            return None
        
        # Step 2: Send initialized notification
        init_notif_response = await httpx_client.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "method": "notifications/initialized",
                "params": {}
            },
            headers={
                "mcp-session-id": session_id,
                "Accept": MCP_ACCEPT_HEADER
            }
        )
        
        if init_notif_response.status_code not in (200, 202):
            print(f"Failed to send initialized notification: HTTP {init_notif_response.status_code}")
            await httpx_client.aclose()
            return None
        
        return (httpx_client, session_id)
    except Exception as e:
        print(f"Failed to create MCP client: {e}")
        return None


async def fetch_mcp_tools(mcp_client: httpx.AsyncClient, session_id: str) -> List[Dict[str, Any]]:
    """
    Fetch available tools from the MCP server using JSON-RPC 2.0.
    
    Args:
        mcp_client: The httpx client connected to the MCP server
        session_id: The MCP session ID
        
    Returns:
        List of tool definitions from the MCP server
    """
    if not mcp_client or not session_id:
        print("MCP client or session ID not available, cannot fetch tools")
        return []
    
    try:
        # Use JSON-RPC 2.0 tools/list method
        tools_response = await mcp_client.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "method": "tools/list",
                "params": {},
                "id": 2
            },
            headers={
                "mcp-session-id": session_id,
                "Accept": MCP_ACCEPT_HEADER
            }
        )
        
        if tools_response.status_code != 200:
            print(f"Failed to fetch tools: HTTP {tools_response.status_code}")
            return []
        
        # Parse JSON-RPC response
        try:
            response_json = tools_response.json()
            
            # Check for JSON-RPC error
            if "error" in response_json:
                print(f"JSON-RPC error: {response_json['error']}")
                return []
            
            # Extract tools from result
            if "result" in response_json and "tools" in response_json["result"]:
                tools_list = response_json["result"]["tools"]
            else:
                print(f"Unexpected tools response format: {response_json}")
                return []
            
            return tools_list
            
        except json.JSONDecodeError as e:
            print(f"Error decoding tools response as JSON: {e}")
            return []
        
    except httpx.ConnectError as e:
        print("Connection Error: Could not connect to MCP server")
        print(f"  Error details: {e}")
        return []
    except httpx.TimeoutException as e:
        print("Timeout Error: MCP server did not respond in time")
        print(f"  Error details: {e}")
        return []
    except Exception as e:
        print(f"Error fetching tools from MCP server: {e}")
        print(f"  Exception type: {type(e).__name__}")
        import traceback
        traceback.print_exc()
        return []


async def register_mcp_tools(app: FastAPI, mcp_url: str = DEFAULT_MCP_URL) -> bool:
    """
    Connect to MCP server, fetch tools, and store them in app state.
    
    This function:
    1. Connects to the MCP server and initializes session
    2. Fetches available tools using JSON-RPC 2.0
    3. Stores the MCP client, session ID, and tools in app.state
    
    Args:
        app: The FastAPI application instance
        mcp_url: The URL of the MCP server (default: http://localhost:8005)
        
    Returns:
        True if tools were successfully registered, False otherwise
    """
    # Connect to MCP server and initialize session
    result = await connect_to_mcp_server(mcp_url)
    if not result:
        print("Failed to connect to MCP server, tools will not be available")
        app.state.mcp_client = None
        app.state.mcp_session_id = None
        app.state.tools = []
        return False
    
    mcp_client, session_id = result
    
    # Store MCP client and session ID in app state
    app.state.mcp_client = mcp_client
    app.state.mcp_session_id = session_id

    # Fetch tools from MCP server
    tools = await fetch_mcp_tools(mcp_client, session_id)
    
    # Store tools in app state
    app.state.tools = tools
    
    return len(tools) > 0


async def close_mcp_connection(mcp_client: Optional[httpx.AsyncClient]) -> None:
    """
    Close the MCP client connection.
    
    Args:
        mcp_client: The httpx client to close
    """
    if mcp_client:
        try:
            await mcp_client.aclose()
            print("MCP client connection closed")
        except Exception as e:
            print(f"Error closing MCP client: {e}")


def get_tools_from_app_state(app: FastAPI) -> List[Dict[str, Any]]:
    """
    Get registered tools from app state.
    
    Args:
        app: The FastAPI application instance
        
    Returns:
        List of tool definitions, or empty list if not available
    """
    return getattr(app.state, "tools", [])


def get_mcp_client_from_app_state(app: FastAPI) -> Optional[httpx.AsyncClient]:
    """
    Get MCP client from app state.
    
    Args:
        app: The FastAPI application instance
        
    Returns:
        httpx.AsyncClient if available, None otherwise
    """
    return getattr(app.state, "mcp_client", None)


def get_mcp_session_id_from_app_state(app: FastAPI) -> Optional[str]:
    """
    Get MCP session ID from app state.
    
    Args:
        app: The FastAPI application instance
        
    Returns:
        Session ID string if available, None otherwise
    """
    return getattr(app.state, "mcp_session_id", None)

