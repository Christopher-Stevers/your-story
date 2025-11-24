# My Story Monorepo

A monorepo containing multiple services, including a FastAPI server with Model Context Protocol (MCP) integration.

## Monorepo Structure

```
.
├── video-editing/          # Video editing service
│   ├── server.py          # FastAPI application
│   ├── requirements.txt   # Service dependencies
│   └── test_*.py          # Test files
├── run.py                  # Monorepo command runner
├── run.ps1                 # PowerShell wrapper
├── run.sh                  # Bash wrapper
├── requirements.txt        # Root dependencies
└── .env                    # Environment variables (root level)
```

## Quick Start with Monorepo Runner

The monorepo includes a command runner (`run.py`) that makes it easy to manage services from the root directory.

### List Available Services

```powershell
python run.py list
```

### Run Commands

**Start a service:**
```powershell
python run.py start video-editing
python run.py server video-editing --port 5000
```

**Run tests:**
```powershell
python run.py test video-editing
python run.py test video-editing -v --tb=short
python run.py test all  # Run tests in all services
```

**Install dependencies:**
```powershell
python run.py install video-editing
python run.py install all  # Install for all services
```

**Using PowerShell wrapper:**
```powershell
.\run.ps1 start video-editing
.\run.ps1 test video-editing
```

**Using Bash (Linux/macOS):**
```bash
./run.sh start video-editing
./run.sh test video-editing
```

## Individual Service: FastAPI Server with MCP Integration

A FastAPI server with Model Context Protocol (MCP) integration, optimized for development with `uv` and `uvicorn`.

## Prerequisites

- Python 3.11+
- [uv](https://github.com/astral-sh/uv) - Fast Python package installer

### Install uv

**Windows (PowerShell):**
```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**macOS/Linux:**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

## Quick Start

### 1. Install Dependencies

```powershell
uv pip install -r requirements.txt
```

### 2. Run the Server (Development Mode)

**Option A: Using uv run (Recommended)**
```powershell
uv run uvicorn server:app --host 0.0.0.0 --port 5000 --reload
```

**Option B: Direct Python execution**
```powershell
uv run python server.py
```

**Option C: Using virtual environment**
```powershell
.\venv\Scripts\Activate.ps1
uvicorn server:app --host 0.0.0.0 --port 5000 --reload
```

The `--reload` flag enables automatic reloading when code changes are detected.

## Development Workflow

### Start Development Server

```powershell
# Start with auto-reload (watch mode)
uv run uvicorn server:app --host 0.0.0.0 --port 5000 --reload
```

The server will:
- Start on `http://localhost:5000`
- Automatically reload when you modify Python files
- Connect to MCP server at `http://localhost:8005` on startup

### Available Endpoints

- `GET /` - Main endpoint
- `GET /health` - Health check endpoint
- `GET /docs` - Interactive API documentation (Swagger UI)
- `GET /redoc` - Alternative API documentation

### Testing the Server

```powershell
# Health check
Invoke-WebRequest -Uri http://localhost:5000/health -UseBasicParsing

# Main endpoint
Invoke-WebRequest -Uri http://localhost:5000/ -UseBasicParsing

# Using curl (if available)
curl http://localhost:5000/health
```

## Project Structure

```
.
├── server.py          # FastAPI application with MCP integration
├── requirements.txt   # Python dependencies
├── README.md         # This file
└── venv/             # Virtual environment (created by uv)
```

## MCP Server Integration

The server automatically connects to an MCP server at `http://localhost:8005` on startup. The MCP client is available in your routes via `app.state.mcp_client`.

### Example Usage

```python
@app.get("/mcp-test")
async def test_mcp():
    if app.state.mcp_client:
        response = await app.state.mcp_client.get("/some-endpoint")
        return {"mcp_response": response.json()}
    return {"error": "MCP client not connected"}
```

### Testing MCP Server Connection

```powershell
# Test if MCP server is running
Test-NetConnection -ComputerName localhost -Port 8005

# Or using HTTP
Invoke-WebRequest -Uri http://localhost:8005 -UseBasicParsing
```

## Dependencies

- **FastAPI** - Modern web framework
- **Uvicorn** - ASGI server with auto-reload
- **httpx** - Async HTTP client for MCP integration

## Development Tips

### Hot Reload

The server runs with `--reload` flag, which means:
- Changes to `.py` files trigger automatic restart
- No need to manually restart the server
- Fast iteration during development

### Debugging

Add print statements or use a debugger. The server will show:
- Connection status to MCP server
- Request/response logs
- Error traces

### Virtual Environment

`uv` automatically manages the virtual environment. The venv is typically created at:
- Windows: `C:\Users\<user>\.venv` (or project-specific)
- The `uv run` command uses this automatically

## Production Deployment

For production, remove the `--reload` flag and use a production ASGI server:

```powershell
uv run uvicorn server:app --host 0.0.0.0 --port 5000 --workers 4
```

Or use a process manager like `systemd`, `supervisor`, or container orchestration.

## Troubleshooting

### Port Already in Use

```powershell
# Find process using port 5000
netstat -ano | findstr :5000

# Kill the process (replace PID with actual process ID)
taskkill /PID <PID> /F
```

### MCP Server Not Connecting

1. Ensure MCP server is running on port 8005
2. Check firewall settings
3. Verify the URL in `server.py` (line 6)

### Dependencies Not Installing

```powershell
# Clear cache and reinstall
uv pip install --upgrade pip
uv pip install -r requirements.txt
```

## License

MIT

