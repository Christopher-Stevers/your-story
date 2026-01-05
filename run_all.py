"""
Root orchestrator to start all microservices.

This script starts all microservices defined in the SERVICES configuration.
Each service runs in a separate terminal window using uvicorn.

Usage:
    python run_all.py              # Start all services
    python run_all.py --service video-editing  # Start specific service
    python run_all.py --port 5000  # Override port for first service
"""
import subprocess
import sys
import os
import time
import tempfile
from pathlib import Path
from typing import Optional

# Service configuration
# Note: Using file paths since Python doesn't support hyphens in module names
SERVICES = {
    "video-editing": {
        "path": "services/video-editing/server.py",
        "port": 5000,
        "name": "Video Editing Service"
    },
    "content-indexing": {
        "path": "services/content-indexing/server.py",
        "port": 5001,
        "name": "Content Indexing Service"
    },
    "content-sharpening": {
        "path": "services/content-sharpening/server.py",
        "port": 5002,
        "name": "Content Sharpening Service"
    },
    "content-planning": {
        "path": "services/content-planning/server.py",
        "port": 5003,
        "name": "Content Planning Service"
    },
    "execute-create-clip": {
        "path": "services/execute_create_clip/server.py",
        "port": 5004,
        "name": "Execute Create Clip Service"
    }
}


def start_service(service_name: str, port: Optional[int] = None) -> None:
    """
    Start a single microservice in a new terminal window.
    
    Args:
        service_name: Name of the service to start
        port: Optional port override
    """
    if service_name not in SERVICES:
        raise ValueError(f"Unknown service: {service_name}")
    
    service_config = SERVICES[service_name]
    file_path = service_config["path"]
    default_port = service_config["port"]
    service_port = port or default_port
    service_name_display = service_config["name"]
    
    root_dir = Path(__file__).parent
    service_dir = root_dir / Path(file_path).parent
    
    # Determine Python executable to use
    if sys.platform == 'win32':
        # On Windows, prefer 'py' launcher, then venv Python, then sys.executable
        # Check if 'py' is available
        try:
            result = subprocess.run(['py', '--version'], capture_output=True, text=True, timeout=2)
            if result.returncode == 0:
                python_executable = 'py'
            else:
                # Try venv Python
                venv_python = root_dir / "venv" / "Scripts" / "python.exe"
                python_executable = str(venv_python) if venv_python.exists() else sys.executable
        except (subprocess.TimeoutExpired, FileNotFoundError):
            # 'py' not available, try venv Python
            venv_python = root_dir / "venv" / "Scripts" / "python.exe"
            python_executable = str(venv_python) if venv_python.exists() else sys.executable
    else:
        # On Unix-like systems, prefer venv Python, then sys.executable
        venv_python = root_dir / "venv" / "bin" / "python"
        python_executable = str(venv_python) if venv_python.exists() else sys.executable
    
    # Build uvicorn command
    # Quote the executable only if it contains spaces or is a full path
    if ' ' in python_executable or (python_executable != 'py' and python_executable != 'python'):
        uvicorn_cmd = f'"{python_executable}" -m uvicorn server:app --app-dir "{service_dir}" --host 0.0.0.0 --port {service_port} --reload'
    else:
        uvicorn_cmd = f'{python_executable} -m uvicorn server:app --app-dir "{service_dir}" --host 0.0.0.0 --port {service_port} --reload'
    
    print(f"Starting {service_name_display} on port {service_port} in new terminal...")
    
    if sys.platform == 'win32':
        # Windows: Launch terminal, set up environment, run uvicorn to start service,
        # then immediately run it again so it's in command history.
        # We use `&` instead of `&&` so the second command runs immediately (doesn't wait for first to finish).
        # The second run will fail (port in use) but the command will be retrievable with up arrow.
        env_setup = f'set PYTHONPATH={root_dir} && set PYTHONUNBUFFERED=1 && cd /d "{root_dir}"'
        # Use `&` to run commands sequentially without waiting for success
        # First uvicorn starts the service, second puts command in history (will fail but that's OK)
        full_cmd = f'title {service_name_display} && {env_setup} & {uvicorn_cmd} & {uvicorn_cmd}'
        # Use start with proper syntax to avoid "Create" error
        # Empty string after start is the window title placeholder
        start_cmd = f'start "" cmd /k "{full_cmd}"'
        subprocess.Popen(
            start_cmd,
            shell=True
        )
    elif sys.platform == 'darwin':
        # macOS: Use osascript to open Terminal.app
        # Build full command with environment setup
        full_cmd = f'cd "{root_dir}" && export PYTHONPATH="{root_dir}" && export PYTHONUNBUFFERED=1 && {uvicorn_cmd}'
        # Escape quotes for osascript
        escaped_cmd = full_cmd.replace('"', '\\"')
        script = f'tell app "Terminal" to do script "{escaped_cmd}"'
        subprocess.Popen(['osascript', '-e', script])
    else:
        # Linux: Try to detect and use available terminal emulator
        # Build full command with environment setup
        full_cmd = f'cd "{root_dir}" && PYTHONPATH="{root_dir}" PYTHONUNBUFFERED=1 {uvicorn_cmd}; exec bash'
        
        # Try common terminal emulators
        terminals = [
            'gnome-terminal',
            'xterm',
            'konsole',
            'xfce4-terminal',
            'mate-terminal',
            'terminator'
        ]
        
        terminal = None
        for term in terminals:
            try:
                # Check if terminal is available
                result = subprocess.run(['which', term], capture_output=True, text=True)
                if result.returncode == 0:
                    terminal = term
                    break
            except Exception:
                continue
        
        if not terminal:
            # Fallback to xterm (usually available on most systems)
            terminal = 'xterm'
            print(f"Warning: Could not detect terminal emulator, using {terminal}")
        
        # Launch terminal with command
        if terminal == 'gnome-terminal':
            subprocess.Popen([
                terminal, '--title', service_name_display, '--', 'bash', '-c', full_cmd
            ])
        elif terminal == 'konsole':
            subprocess.Popen([
                terminal, '--title', service_name_display, '-e', 'bash', '-c', full_cmd
            ])
        elif terminal in ('mate-terminal', 'terminator'):
            subprocess.Popen([
                terminal, '--title', service_name_display, '-e', f'bash -c "{full_cmd}"'
            ])
        elif terminal == 'xfce4-terminal':
            subprocess.Popen([
                terminal, '--title', service_name_display, '--command', f'bash -c "{full_cmd}"'
            ])
        else:
            # xterm and others
            subprocess.Popen([
                terminal, '-title', service_name_display, '-e', 'bash', '-c', full_cmd
            ])
    
    print(f"  {service_name_display} should be opening in a new terminal window...")
    print()


def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Start all microservices or a specific service in separate terminal windows",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python run_all.py                    # Start all services
  python run_all.py --service video-editing  # Start only video-editing
  python run_all.py --port 5000        # Override port for first service
        """
    )
    
    parser.add_argument(
        "--service",
        choices=list(SERVICES.keys()),
        help="Start only a specific service"
    )
    
    parser.add_argument(
        "--port",
        type=int,
        help="Port number for the service (only used with --service)"
    )
    
    args = parser.parse_args()
    
    # Determine which services to start
    if args.service:
        services_to_start = [args.service]
    else:
        services_to_start = list(SERVICES.keys())
    
    print("=" * 60)
    print("Starting Microservices in Separate Terminals")
    print("=" * 60)
    print()
    
    # Start all services
    for service_name in services_to_start:
        port = args.port if args.service == service_name else None
        start_service(service_name, port)
        time.sleep(0.5)  # Small delay between starts to avoid window overlap
    
    print("=" * 60)
    print("All services started!")
    print("=" * 60)
    print()
    print("Services running in separate terminal windows:")
    for service_name in services_to_start:
        service_config = SERVICES[service_name]
        port = args.port if args.service == service_name else service_config["port"]
        print(f"  - {service_config['name']}: http://localhost:{port}")
    print()
    print("Each service is running in its own terminal window.")
    print("You can stop individual services by pressing Ctrl+C in their respective windows.")
    print()


if __name__ == "__main__":
    main()
