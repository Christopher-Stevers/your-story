#!/usr/bin/env python3
"""
Monorepo command runner for managing services.

Usage:
    python run.py <command> [service] [options]
    
Examples:
    python run.py start video-editing
    python run.py test video-editing
    python run.py test all
    python run.py install all
    python run.py server video-editing --port 5000
"""

import os
import sys
import subprocess
import argparse
import shutil
from pathlib import Path
from typing import List, Optional


def _command_exists(cmd: str) -> bool:
    """Check if a command exists in PATH."""
    return shutil.which(cmd) is not None

# Root directory of the monorepo
ROOT_DIR = Path(__file__).parent.resolve()

# Known services (can be auto-discovered)
SERVICES = {
    "video-editing": {
        "path": "video-editing",
        "server": "server:app",
        "port": 5000,
        "commands": {
            "start": "uvicorn server:app --host 0.0.0.0 --port {port} --reload",
            "test": "pytest -v",
            "install": "pip install -r requirements.txt",
        }
    },
    "content-indexing": {
        "path": "content-indexing",
        "server": "server:app",
        "port": 5001,
        "commands": {
            "start": "uvicorn server:app --host 0.0.0.0 --port {port} --reload",
            "test": "pytest -v",
            "install": "pip install -r requirements.txt",
        }
    }
}


def discover_services() -> dict:
    """Auto-discover services in the monorepo."""
    services = {}
    root = Path(ROOT_DIR)
    
    # Look for directories that contain server.py or have a requirements.txt
    for item in root.iterdir():
        if item.is_dir() and not item.name.startswith('.') and item.name not in ['venv', '__pycache__', 'node_modules']:
            server_file = item / "server.py"
            req_file = item / "requirements.txt"
            
            if server_file.exists() or req_file.exists():
                service_name = item.name
                services[service_name] = {
                    "path": str(item.relative_to(root)),
                    "server": "server:app" if server_file.exists() else None,
                    "port": 5000 + len(services),  # Auto-assign ports
                    "commands": {
                        "start": f"uvicorn server:app --host 0.0.0.0 --port {{port}} --reload" if server_file.exists() else None,
                        "test": "pytest -v" if (item / "test_*.py").exists() else None,
                        "install": "pip install -r requirements.txt" if req_file.exists() else None,
                    }
                }
    
    return services


def get_services() -> dict:
    """Get services, merging discovered with known."""
    discovered = discover_services()
    # Merge with known services (known takes precedence)
    merged = {**discovered, **SERVICES}
    return merged


def run_command(service_name: str, command: str, extra_args: List[str] = None, port: Optional[int] = None) -> int:
    """Run a command in a specific service directory."""
    services = get_services()
    
    if service_name not in services:
        print(f"Error: Service '{service_name}' not found.")
        print(f"Available services: {', '.join(services.keys())}")
        return 1
    
    service = services[service_name]
    service_path = ROOT_DIR / service["path"]
    
    if not service_path.exists():
        print(f"Error: Service path '{service_path}' does not exist.")
        return 1
    
    # Get the command template
    cmd_template = service["commands"].get(command)
    if not cmd_template:
        print(f"Error: Command '{command}' not available for service '{service_name}'.")
        print(f"Available commands: {', '.join(service['commands'].keys())}")
        return 1
    
    # Use provided port or service default
    use_port = port or service.get("port", 5000)
    
    # Format command with port
    if "{port}" in cmd_template:
        cmd_str = cmd_template.format(port=use_port)
    else:
        cmd_str = cmd_template
    
    # Split command into parts
    cmd_parts = cmd_str.split()
    
    # For pytest, use python -m pytest if pytest is not directly available
    if cmd_parts[0] == "pytest" and not _command_exists("pytest"):
        cmd_parts = ["python", "-m", "pytest"] + cmd_parts[1:]
    
    # For uvicorn, use python -m uvicorn if uvicorn is not directly available
    if cmd_parts[0] == "uvicorn" and not _command_exists("uvicorn"):
        cmd_parts = ["python", "-m", "uvicorn"] + cmd_parts[1:]
    
    # Add extra arguments if provided
    if extra_args:
        cmd_parts.extend(extra_args)
    
    print(f"Running '{command}' in service '{service_name}'...")
    print(f"Directory: {service_path}")
    print(f"Command: {' '.join(cmd_parts)}")
    print("-" * 60)
    
    # Prepare environment
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT_DIR)
    
    # Try to use venv python if available
    venv_python = ROOT_DIR / "venv" / "Scripts" / "python.exe"
    if venv_python.exists() and sys.platform == "win32":
        # On Windows, use venv python
        if cmd_parts[0] == "python":
            cmd_parts[0] = str(venv_python)
        elif cmd_parts[0] in ["pytest", "uvicorn"]:
            # Already handled above
            pass
    
    # Change to service directory and run command
    try:
        result = subprocess.run(
            cmd_parts,
            cwd=service_path,
            env=env
        )
        return result.returncode
    except KeyboardInterrupt:
        print("\nCommand interrupted by user.")
        return 130
    except Exception as e:
        print(f"Error running command: {e}")
        return 1


def run_all_services(command: str, extra_args: List[str] = None) -> int:
    """Run a command in all services."""
    services = get_services()
    exit_codes = []
    
    print(f"Running '{command}' in all services...")
    print("=" * 60)
    
    for service_name in sorted(services.keys()):
        print(f"\n[{service_name}]")
        exit_code = run_command(service_name, command, extra_args)
        exit_codes.append(exit_code)
        if exit_code != 0:
            print(f"Warning: Command failed in '{service_name}'")
    
    print("\n" + "=" * 60)
    print(f"Completed. {len([e for e in exit_codes if e == 0])}/{len(exit_codes)} services succeeded.")
    
    # Return 0 if all succeeded, 1 otherwise
    return 0 if all(e == 0 for e in exit_codes) else 1


def run_server(service_name: str, port: Optional[int] = None, extra_args: List[str] = None) -> int:
    """Run the server for a service."""
    return run_command(service_name, "start", extra_args, port)


def main():
    parser = argparse.ArgumentParser(
        description="Monorepo command runner",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python run.py start video-editing
  python run.py test video-editing
  python run.py test all
  python run.py install all
  python run.py server video-editing --port 5001
  python run.py test video-editing -v --tb=short
        """
    )
    
    parser.add_argument(
        "command",
        choices=["start", "test", "install", "server", "list"],
        help="Command to run"
    )
    
    parser.add_argument(
        "service",
        nargs="?",
        default="all",
        help="Service name or 'all' (default: all)"
    )
    
    parser.add_argument(
        "--port", "-p",
        type=int,
        help="Port number (for server/start commands)"
    )
    
    parser.add_argument(
        "extra_args",
        nargs=argparse.REMAINDER,
        help="Extra arguments to pass to the command"
    )
    
    args = parser.parse_args()
    
    # Handle list command
    if args.command == "list":
        services = get_services()
        print("Available services:")
        for name, service in sorted(services.items()):
            print(f"  - {name}: {service['path']}")
        return 0
    
    # Handle server command (alias for start)
    if args.command == "server":
        if args.service == "all":
            print("Error: Cannot run server for 'all' services. Specify a service name.")
            return 1
        return run_server(args.service, args.port, args.extra_args)
    
    # Handle start command
    if args.command == "start":
        if args.service == "all":
            print("Error: Cannot start 'all' services at once. Specify a service name.")
            return 1
        return run_server(args.service, args.port, args.extra_args)
    
    # Handle other commands
    if args.service == "all":
        return run_all_services(args.command, args.extra_args)
    else:
        return run_command(args.service, args.command, args.extra_args, args.port)


if __name__ == "__main__":
    sys.exit(main())

