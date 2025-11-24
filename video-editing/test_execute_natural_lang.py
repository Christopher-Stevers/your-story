"""
Tests for execute_natural_lang.py functions.
Run with: uv run pytest test_execute_natural_lang.py -v
"""
import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from fastapi import FastAPI, UploadFile, Request
from io import BytesIO
import sys
import os
from unittest.mock import Mock, AsyncMock

# Add the current directory to the path to import execute_natural_lang
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import the function from execute_natural_lang
from execute_natural_lang import execute_chat_request

# Import register_tools functions
from register_tools import (
    connect_to_mcp_server,
    fetch_mcp_tools,
    register_mcp_tools,
    get_tools_from_app_state,
    get_mcp_client_from_app_state,
    DEFAULT_MCP_URL
)


class TestExecuteNaturalLang:
    """Test cases for the execute_chat_request function from execute_natural_lang.py"""

    def _create_mock_request(self, app: FastAPI = None) -> Request:
        """Helper method to create a mock Request object with app.state"""
        if app is None:
            app = FastAPI()
        
        # Create a mock request object
        request = Mock(spec=Request)
        request.app = app
        return request

    @pytest.mark.asyncio
    async def test_execute_chat_request_function_direct(self):
        """Test the execute_chat_request function directly"""
        # Create a test app and mock request
        app = FastAPI()
        request = self._create_mock_request(app)
        
        # Optionally register MCP tools (will use mock if MCP server not available)
        # For unit tests, we can skip this and just use mock tools
        mcp_client = await connect_to_mcp_server(DEFAULT_MCP_URL)
        if mcp_client:
            app.state.mcp_client = mcp_client
            tools_list = await fetch_mcp_tools(mcp_client)
            app.state.tools = tools_list
            # Extract tool names
            tools = [t.get("name") for t in tools_list if isinstance(t, dict) and t.get("name")]
        else:
            # Use mock tools if MCP server not available
            app.state.mcp_client = None
            app.state.tools = []
            tools = ["tool1", "tool2"]
        
        # Create mock UploadFile objects
        file1_content = b"Test content for file 1"
        file2_content = b"Test content for file 2"
        
        # Create UploadFile objects
        file1 = UploadFile(
            filename="test1.txt",
            file=BytesIO(file1_content)
        )
        file1.content_type = "text/plain"
        
        file2 = UploadFile(
            filename="test2.txt",
            file=BytesIO(file2_content)
        )
        file2.content_type = "text/plain"
        
        some_string = "test message"
        
        # Call the function directly with request object
        result = await execute_chat_request(request, file1, file2, some_string, tools)
        
        # Assertions
        assert result["filename_1"] == "test1.txt"
        assert result["filename_2"] == "test2.txt"
        assert result["content_type_1"] == "text/plain"
        assert result["content_type_2"] == "text/plain"
        assert result["received_string"] == "test message"
        
        # Cleanup
        if mcp_client:
            await mcp_client.aclose()

    @pytest.mark.asyncio
    async def test_execute_chat_request_different_file_types(self):
        """Test with different file types"""
        # Create a test app and mock request
        app = FastAPI()
        request = self._create_mock_request(app)
        
        # Set up mock MCP client (or use real one if available)
        mcp_client = await connect_to_mcp_server(DEFAULT_MCP_URL)
        if mcp_client:
            app.state.mcp_client = mcp_client
        else:
            app.state.mcp_client = None
        
        file1_content = b'{"key": "value"}'
        file2_content = b"fake image content"
        
        file1 = UploadFile(
            filename="data.json",
            file=BytesIO(file1_content)
        )
        file1.content_type = "application/json"
        
        file2 = UploadFile(
            filename="image.png",
            file=BytesIO(file2_content)
        )
        file2.content_type = "image/png"
        
        some_string = "process these files"
        tools = ["json_parser", "image_processor"]
        
        result = await execute_chat_request(request, file1, file2, some_string, tools)
        
        assert result["filename_1"] == "data.json"
        assert result["filename_2"] == "image.png"
        assert result["content_type_1"] == "application/json"
        assert result["content_type_2"] == "image/png"
        assert result["received_string"] == "process these files"
        
        # Cleanup
        if mcp_client:
            await mcp_client.aclose()

    @pytest.mark.asyncio
    async def test_execute_chat_request_special_characters(self):
        """Test with special characters in string"""
        # Create a test app and mock request
        app = FastAPI()
        request = self._create_mock_request(app)
        app.state.mcp_client = None  # Mock MCP client for this test
        
        file1_content = b"Test content"
        file2_content = b"Test content"
        
        file1 = UploadFile(
            filename="test1.txt",
            file=BytesIO(file1_content)
        )
        file1.content_type = "text/plain"
        
        file2 = UploadFile(
            filename="test2.txt",
            file=BytesIO(file2_content)
        )
        file2.content_type = "text/plain"
        
        special_string = "Hello! @#$%^&*() 测试 🚀"
        tools = ["text_processor"]
        
        result = await execute_chat_request(request, file1, file2, special_string, tools)
        
        assert result["received_string"] == special_string
        assert result["filename_1"] == "test1.txt"
        assert result["filename_2"] == "test2.txt"

    @pytest.mark.asyncio
    async def test_execute_chat_request_large_string(self):
        """Test with a large string parameter"""
        # Create a test app and mock request
        app = FastAPI()
        request = self._create_mock_request(app)
        app.state.mcp_client = None  # Mock MCP client for this test
        
        file1_content = b"Test content"
        file2_content = b"Test content"
        
        file1 = UploadFile(
            filename="test1.txt",
            file=BytesIO(file1_content)
        )
        file1.content_type = "text/plain"
        
        file2 = UploadFile(
            filename="test2.txt",
            file=BytesIO(file2_content)
        )
        file2.content_type = "text/plain"
        
        large_string = "a" * 1000
        tools = ["text_processor"]
        
        result = await execute_chat_request(request, file1, file2, large_string, tools)
        
        assert result["received_string"] == large_string
        assert len(result["received_string"]) == 1000

    @pytest.mark.asyncio
    async def test_execute_chat_request_response_structure(self):
        """Test that the response has the correct structure"""
        # Create a test app and mock request
        app = FastAPI()
        request = self._create_mock_request(app)
        app.state.mcp_client = None  # Mock MCP client for this test
        
        file1_content = b"Test content"
        file2_content = b"Test content"
        
        file1 = UploadFile(
            filename="test1.txt",
            file=BytesIO(file1_content)
        )
        file1.content_type = "text/plain"
        
        file2 = UploadFile(
            filename="test2.txt",
            file=BytesIO(file2_content)
        )
        file2.content_type = "text/plain"
        
        some_string = "test"
        tools = ["test_tool"]
        
        result = await execute_chat_request(request, file1, file2, some_string, tools)
        
        # Check that all required keys are present
        assert "filename_1" in result
        assert "content_type_1" in result
        assert "filename_2" in result
        assert "content_type_2" in result
        assert "received_string" in result
        
        # Check that all values are strings (except content_type which can be None)
        assert isinstance(result["filename_1"], str)
        assert isinstance(result["filename_2"], str)
        assert isinstance(result["received_string"], str)
        assert result["content_type_1"] is None or isinstance(result["content_type_1"], str)
        assert result["content_type_2"] is None or isinstance(result["content_type_2"], str)


class TestExecuteNaturalLangIntegration:
    """Integration tests using FastAPI TestClient"""
    
    def _create_mock_request(self, app: FastAPI = None) -> Request:
        """Helper method to create a mock Request object with app.state"""
        if app is None:
            app = FastAPI()
        
        # Create a mock request object
        request = Mock(spec=Request)
        request.app = app
        return request
    
    @pytest.mark.asyncio
    async def test_execute_chat_request_with_registered_tools(self):
        """Test with registered MCP tools"""
        # Create a test app
        app = FastAPI()
        
        # Register MCP tools (will use mock if MCP server not available)
        await register_mcp_tools(app, DEFAULT_MCP_URL)
        
        # Get registered tools
        tools = get_tools_from_app_state(app)
        tool_names = [t.get("name") for t in tools if isinstance(t, dict) and t.get("name")]
        
        # If no tools registered, use mock tools
        if not tool_names:
            tool_names = ["tool1", "tool2"]
        
        # Create a test request
        request = self._create_mock_request(app)
        
        # Create test files
        file1_content = b"Test content for file 1"
        file2_content = b"Test content for file 2"
        
        file1 = UploadFile(
            filename="test1.txt",
            file=BytesIO(file1_content)
        )
        file1.content_type = "text/plain"
        
        file2 = UploadFile(
            filename="test2.txt",
            file=BytesIO(file2_content)
        )
        file2.content_type = "text/plain"
        
        some_string = "test message"
        
        # Call the function with registered tools
        result = await execute_chat_request(request, file1, file2, some_string, tool_names)
        
        # Assertions
        assert result["filename_1"] == "test1.txt"
        assert result["filename_2"] == "test2.txt"
        assert result["content_type_1"] == "text/plain"
        assert result["content_type_2"] == "text/plain"
        assert result["received_string"] == "test message"
        
        # Cleanup
        mcp_client = get_mcp_client_from_app_state(app)
        if mcp_client:
            await mcp_client.aclose()
    
    def test_execute_chat_request_via_endpoint(self):
        """Test the function when used as a FastAPI endpoint"""
        # Create a test app with the function
        app = FastAPI()
        app.post("/handle-chat-request")(execute_chat_request)
        
        # Set up mock app state (TestClient doesn't support async lifespan)
        app.state.mcp_client = None
        app.state.tools = []
        
        client = TestClient(app)
        
        file1_content = b"Test content for file 1"
        file2_content = b"Test content for file 2"
        
        files = {
            "file1": ("test1.txt", BytesIO(file1_content), "text/plain"),
            "file2": ("test2.txt", BytesIO(file2_content), "text/plain")
        }
        
        data = {
            "some_string": "test message"
        }
        
        params = {
            "tools": ["tool1", "tool2"]
        }
        
        response = client.post("/handle-chat-request", files=files, data=data, params=params)
        
        assert response.status_code == 200
        result = response.json()
        
        assert result["filename_1"] == "test1.txt"
        assert result["filename_2"] == "test2.txt"
        assert result["content_type_1"] == "text/plain"
        assert result["content_type_2"] == "text/plain"
        assert result["received_string"] == "test message"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

