from fastapi import UploadFile, File, Form, Query, Request
from openai import OpenAI
import os
import base64
import json
import httpx
from pathlib import Path
from dotenv import load_dotenv

# MCP Accept header for JSON-RPC 2.0
MCP_ACCEPT_HEADER = "application/json, text/event-stream"

# Load .env from root directory (parent of video-editing)
root_dir = Path(__file__).parent.parent
load_dotenv(root_dir / '.env')

async def execute_chat_request(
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
    ),
    tools: list[str] = Query(
        ...,
        description="Tool to use for the request"
    ),
    default_output_file_name: str = Form(
        ...,
        description="Default output file name"
    )
):
    """
    Handle a chat request with file uploads and call GPT chat completions API.
    
    This endpoint accepts two files and a string parameter, then calls the
    OpenAI GPT chat completions API with the tools and message.
    
    **Example Request:**
    - file1: A PDF document
    - file2: An image file
    - some_string: "Process these files"
    - tools: ["tool1", "tool2"]
    
    **Example Response:**
    ```json
    {
        "filename_1": "document1.pdf",
        "filename_2": "image1.jpg",
        "received_string": "Process these files",
        "tools": ["tool1", "tool2"],
        "gpt_response": {...}
    }
    ```
    """
    # Read file contents (for potential future use)
    # file1_content = await file1.read()
    # file2_content = await file2.read()
    
    # Ensure environment variables are loaded (from .env file)
    # load_dotenv() is called at module level, but call again to be sure
    root_dir = Path(__file__).parent.parent
    load_dotenv(root_dir / '.env', override=True)
    
    # Initialize OpenAI client
    # OpenAI client will automatically check OPENAI_API_KEY from environment
    # If not found, it will raise an error with a helpful message
    api_key = os.getenv("OPENAI_API_KEY")
    
    if not api_key:
        print("ERROR: OPENAI_API_KEY not found")
        raise ValueError(
            "OPENAI_API_KEY environment variable is not set. "
            "Please set it in your .env file (OPENAI_API_KEY=your-key) or as a system environment variable."
        )
    
    print(f"\n✓ OpenAI API key loaded (length: {len(api_key)} characters)")
    openai_client = OpenAI(api_key=api_key)
    
    # Get MCP client and session ID from app state
    mcp_client = request.app.state.mcp_client if hasattr(request.app.state, 'mcp_client') else None
    mcp_session_id = request.app.state.mcp_session_id if hasattr(request.app.state, 'mcp_session_id') else None
    
    # Prepare initial messages for GPT
    messages = [
        {
            "role": "user",
            "content": some_string
        }
    ]
    
    # Convert tools list to OpenAI tools format
    # Get actual tool definitions from MCP server if available
    openai_tools = []
    if mcp_client and mcp_session_id:
        try:
            # Get tool definitions from MCP server using JSON-RPC 2.0
            tools_response = await mcp_client.post(
                "/mcp",
                json={
                    "jsonrpc": "2.0",
                    "method": "tools/list",
                    "params": {},
                    "id": 2
                },
                headers={
                    "mcp-session-id": mcp_session_id,
                    "Accept": MCP_ACCEPT_HEADER
                }
            )
            if tools_response.status_code == 200:
                response_json = tools_response.json()
                if "error" not in response_json and "result" in response_json:
                    mcp_tools = response_json["result"].get("tools", [])
                    # Convert MCP tools to OpenAI format
                    for tool_name in tools:
                        # Find matching tool in MCP response
                        matching_tool = next((t for t in mcp_tools if t.get("name") == tool_name), None)
                        
                        if matching_tool:
                            openai_tools.append({
                                "type": "function",
                                "function": {
                                    "name": matching_tool.get("name", tool_name),
                                    "description": matching_tool.get("description", f"Tool: {tool_name}"),
                                    "parameters": matching_tool.get("inputSchema", {
                                        "type": "object",
                                        "properties": {},
                                        "required": []
                                    })
                                }
                            })
                        else:
                            # Fallback: create basic tool definition
                            openai_tools.append({
                                "type": "function",
                                "function": {
                                    "name": tool_name,
                                    "description": f"Tool: {tool_name}",
                                    "parameters": {
                                        "type": "object",
                                        "properties": {},
                                        "required": []
                                    }
                                }
                            })
        except Exception as e:
            print(f"Error getting tools from MCP: {e}")
            # Fallback: create basic tool definitions
            for tool_name in tools:
                openai_tools.append({
                    "type": "function",
                    "function": {
                        "name": tool_name,
                        "description": f"Tool: {tool_name}",
                        "parameters": {
                            "type": "object",
                            "properties": {},
                            "required": []
                        }
                    }
                })
    else:
        # No MCP client, create basic tool definitions
        for tool_name in tools:
            openai_tools.append({
                "type": "function",
                "function": {
                    "name": tool_name,
                    "description": f"Tool: {tool_name}",
                    "parameters": {
                        "type": "object",
                        "properties": {},
                        "required": []
                    }
                }
            })
    
    # First call to GPT with tools
    try:
        print("\n" + "="*80)
        print("FIRST OPENAI API CALL - Initial Request")
        print("="*80)
        print(f"Model: gpt-4o")
        
        print("-"*80)
        
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            messages=messages,
            tools=openai_tools if openai_tools else None,
            tool_choice="auto" if openai_tools else None
        )
        
        print("\nFIRST OPENAI API RESPONSE - Completed")
        print("="*80)
        print(f"Response ID: {response.id}")
        print(f"Model: {response.model}")
        print(f"Finish Reason: {response.choices[0].finish_reason}")
        print(f"Content: {response.choices[0].message.content}")
        print(f"Tool Calls: {len(response.choices[0].message.tool_calls or [])}")
        if response.choices[0].message.tool_calls:
            for i, tc in enumerate(response.choices[0].message.tool_calls):
                print(f"  Tool Call {i+1}:")
                print(f"    ID: {tc.id}")
                print(f"    Function: {tc.function.name}")
                print(f"    Arguments: {tc.function.arguments}")
        print(f"Usage: {response.usage.prompt_tokens} prompt + {response.usage.completion_tokens} completion = {response.usage.total_tokens} total tokens")
        print("="*80 + "\n")
        
        # Add assistant's message to conversation
        assistant_message = response.choices[0].message
        messages.append({
            "role": assistant_message.role,
            "content": assistant_message.content,
            "tool_calls": [
                {
                    "id": tc.id,
                    "type": tc.type,
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments
                    }
                } for tc in (assistant_message.tool_calls or [])
            ] if assistant_message.tool_calls else None
        })
        
        # Execute tool calls if any
        if assistant_message.tool_calls:
            print("\n" + "="*80)
            print("TOOL EXECUTION")
            print("="*80)
            tool_results = []
            for tool_call in assistant_message.tool_calls:
                tool_name = tool_call.function.name
                tool_args = json.loads(tool_call.function.arguments)
                
                print(f"\nExecuting tool: {tool_name}")
                print(f"Arguments: {json.dumps(tool_args, indent=2)}")
                
                # Execute tool via MCP server using JSON-RPC 2.0
                tool_result = None
                if mcp_client and mcp_session_id:
                    try:
                        # Call MCP tool using JSON-RPC 2.0 tools/call method
                        tool_response = await mcp_client.post(
                            "/mcp",
                            json={
                                "jsonrpc": "2.0",
                                "method": "tools/call",
                                "params": {
                                    "name": tool_name,
                                    "arguments": tool_args
                                },
                                "id": 3
                            },
                            headers={
                                "mcp-session-id": mcp_session_id,
                                "Accept": "application/json, text/event-stream"
                            }
                        )
                        if tool_response.status_code == 200:
                            response_json = tool_response.json()
                            # Check for JSON-RPC error
                            if "error" in response_json:
                                error_info = response_json["error"]
                                tool_result = {
                                    "error": error_info.get("message", "Unknown error"),
                                    "code": error_info.get("code"),
                                    "data": error_info.get("data")
                                }
                                print(f"Tool execution FAILED: {error_info.get('message')}")
                            elif "result" in response_json:
                                # Extract content from result
                                result = response_json["result"]
                                if "content" in result and isinstance(result["content"], list):
                                    # Format content array into readable text
                                    content_texts = []
                                    for content_item in result["content"]:
                                        if isinstance(content_item, dict):
                                            if content_item.get("type") == "text":
                                                content_texts.append(content_item.get("text", ""))
                                            else:
                                                content_texts.append(str(content_item))
                                    tool_result = {"text": "\n".join(content_texts), "raw": result}
                                else:
                                    tool_result = result
                        else:
                            tool_result = {"error": f"Tool execution failed: HTTP {tool_response.status_code}"}
                            print(f"Tool execution FAILED: Status {tool_response.status_code}")
                            try:
                                error_text = tool_response.text
                                print(f"Error response: {error_text}")
                            except Exception:
                                pass
                    except Exception as e:
                        tool_result = {"error": f"Tool execution error: {str(e)}"}
                        print(f"Tool execution ERROR: {str(e)}")
                else:
                    tool_result = {"error": "MCP client or session not available"}
                    print("MCP client or session not available")
                
                # Add tool result to messages
                tool_results.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "name": tool_name,
                    "content": json.dumps(tool_result)
                })
            
            print("="*80 + "\n")
            
            # Add tool results to messages
            messages.extend(tool_results)
            
            # Second call to GPT with tool results
            print("\n" + "="*80)
            print("SECOND OPENAI API CALL - With Tool Results")
            print("="*80)
            print(f"Model: gpt-4o")
            print("-"*80)
            
            final_response = openai_client.chat.completions.create(
                model="gpt-4o",
                messages=messages
            )
            
            print("\nSECOND OPENAI API RESPONSE - Final Response")
            print("="*80)
            print(f"Response ID: {final_response.id}")
            print(f"Model: {final_response.model}")
            print(f"Finish Reason: {final_response.choices[0].finish_reason}")
            print(f"Final Content: {final_response.choices[0].message.content}")
            print(f"Usage: {final_response.usage.prompt_tokens} prompt + {final_response.usage.completion_tokens} completion = {final_response.usage.total_tokens} total tokens")
            print("="*80 + "\n")
            
            # Get final response content
            final_content = final_response.choices[0].message.content
            
            # Return final result
            return {
                "default_output_file_name": default_output_file_name,
                "filename_1": file1.filename,
                "content_type_1": file1.content_type,
                "filename_2": file2.filename,
                "content_type_2": file2.content_type,
                "received_string": some_string,
                "tools": tools,
                "final_response": final_content,
                "conversation": messages,
                "usage": {
                    "prompt_tokens": final_response.usage.prompt_tokens,
                    "completion_tokens": final_response.usage.completion_tokens,
                    "total_tokens": final_response.usage.total_tokens
                }
            }
        else:
            # No tool calls, return initial response
            print("\n" + "="*80)
            print("NO TOOL CALLS - Returning initial response")
            print("="*80)
            print(f"Final Content: {assistant_message.content}")
            print("="*80 + "\n")
            
            return {
        "filename_1": file1.filename,
        "content_type_1": file1.content_type,
        "filename_2": file2.filename,
        "content_type_2": file2.content_type,
                "received_string": some_string,
                "tools": tools,
                "final_response": assistant_message.content,
                "conversation": messages,
                "usage": {
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens,
                    "total_tokens": response.usage.total_tokens
                }
            }
            
    except Exception as e:
        print("\n" + "="*80)
        print("OPENAI API ERROR")
        print("="*80)
        print(f"Error Type: {type(e).__name__}")
        print(f"Error Message: {str(e)}")
        print("="*80 + "\n")
        
        return {
            "filename_1": file1.filename,
            "content_type_1": file1.content_type,
            "filename_2": file2.filename,
            "content_type_2": file2.content_type,
            "received_string": some_string,
            "tools": tools,
            "error": str(e),
            "error_type": type(e).__name__
        }

