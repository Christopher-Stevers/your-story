"""
Root orchestrator to start all microservices.

This script starts all microservices defined in the SERVICES configuration.
Each service runs in a separate process using uvicorn.

Usage:
    python run_all.py              # Start all services
    python run_all.py --service video-editing  # Start specific service
    python run_all.py --port 5000  # Override port for first service
"""
import subprocess
import sys
import signal
import time
import os
import threading
from pathlib import Path
from typing import Dict, List, Optional

# Import select for non-blocking I/O (Unix only)
if sys.platform != 'win32':
    import select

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

# Store process references for cleanup
processes: List[subprocess.Popen] = []

def start_service(service_name: str, port: Optional[int] = None) -> subprocess.Popen:
    """
    Start a single microservice.
    
    Args:
        service_name: Name of the service to start
        port: Optional port override
        
    Returns:
        subprocess.Popen: Process object for the started service
    """
    if service_name not in SERVICES:
        raise ValueError(f"Unknown service: {service_name}")
    
    service_config = SERVICES[service_name]
    file_path = service_config["path"]
    default_port = service_config["port"]
    service_port = port or default_port
    service_name_display = service_config["name"]
    
    # Convert file path to module path for uvicorn
    # e.g., "services/video-editing/server.py" -> "services.video-editing.server:app"
    # But Python doesn't support hyphens, so we use the file path directly
    # Uvicorn can handle file paths with --app-dir
    root_dir = Path(__file__).parent
    
    # Prefer venv Python if it exists, otherwise use sys.executable
    venv_python = root_dir / "venv" / "Scripts" / "python.exe"
    if sys.platform != 'win32':
        venv_python = root_dir / "venv" / "bin" / "python"
    
    python_executable = str(venv_python) if venv_python.exists() else sys.executable
    
    # Build uvicorn command using file path
    cmd = [
        python_executable,
        "-m",
        "uvicorn",
        "server:app",
        "--app-dir",
        str(root_dir / Path(file_path).parent),
        "--host",
        "0.0.0.0",
        "--port",
        str(service_port),
        "--reload"
    ]
    
    print(f"Starting {service_name_display} on port {service_port}...")
    print(f"  Command: {' '.join(cmd)}")
    
    # Set PYTHONPATH to include root directory so shared modules can be imported
    env = os.environ.copy()
    pythonpath = env.get('PYTHONPATH', '')
    if pythonpath:
        env['PYTHONPATH'] = f"{str(root_dir)};{pythonpath}"
    else:
        env['PYTHONPATH'] = str(root_dir)
    
    # Set PYTHONUNBUFFERED to ensure print statements show up immediately
    env['PYTHONUNBUFFERED'] = '1'
    
    # Start the process with a new process group to handle child processes better
    # This is especially important for uvicorn --reload which spawns child processes
    kwargs = {
        'stdout': subprocess.PIPE,
        'stderr': subprocess.PIPE,
        'text': True,
        'bufsize': 1,
        'env': env
    }
    
    if sys.platform != 'win32':
        # On Unix, create a new process group
        kwargs['start_new_session'] = True
    
    process = subprocess.Popen(cmd, **kwargs)
    
    # Store process reference with service name for logging
    process_info = {
        'process': process,
        'name': service_name_display,
        'port': service_port
    }
    processes.append(process_info)
    
    # Start threads to capture stdout and stderr
    def log_output(pipe, label):
        """Log output from a pipe"""
        try:
            for line in iter(pipe.readline, ''):
                if line:
                    print(f"[{service_name_display}] {label}: {line.rstrip()}")
        except (ValueError, OSError, IOError) as e:
            # Pipe closed or process ended - this is normal during reloads
            # Only log if it's an unexpected error
            if "closed" not in str(e).lower() and "bad file descriptor" not in str(e).lower():
                print(f"[{service_name_display}] Error reading {label}: {e}")
        except Exception as e:
            # Other unexpected errors
            print(f"[{service_name_display}] Error reading {label}: {e}")
        finally:
            try:
                if not pipe.closed:
                    pipe.close()
            except Exception:
                pass
    
    stdout_thread = threading.Thread(
        target=log_output,
        args=(process.stdout, "STDOUT"),
        daemon=True
    )
    stderr_thread = threading.Thread(
        target=log_output,
        args=(process.stderr, "STDERR"),
        daemon=True
    )
    stdout_thread.start()
    stderr_thread.start()
    
    # Print output in real-time (non-blocking)
    print(f"  Process ID: {process.pid}")
    print(f"  {service_name_display} starting on port {service_port}...")
    print()
    
    return process_info

def cleanup_processes():
    """Clean up all started processes"""
    print("\nShutting down services...")
    for process_info in processes:
        process = process_info['process']
        service_name = process_info.get('name', 'Unknown')
        try:
            # Check if process is still running
            if process.poll() is None:
                # Process is still running, terminate it
                if sys.platform != 'win32':
                    # On Unix, kill the entire process group
                    try:
                        os.killpg(os.getpgid(process.pid), signal.SIGTERM)
                    except (OSError, ProcessLookupError):
                        # Process group doesn't exist or process already dead
                        process.terminate()
                else:
                    # On Windows, just terminate
                    process.terminate()
                
                try:
                    process.wait(timeout=5)
                    print(f"  Stopped {service_name} (PID {process.pid})")
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=2)
                    print(f"  Killed {service_name} (PID {process.pid})")
            else:
                # Process already exited
                print(f"  {service_name} (PID {process.pid}) already stopped")
        except ProcessLookupError:
            # Process already dead
            print(f"  {service_name} (PID {process.pid}) already stopped")
        except Exception as e:
            print(f"  Error stopping {service_name}: {e}")
    processes.clear()
    print("All services stopped.")

def signal_handler(sig, frame):
    """Handle Ctrl+C gracefully"""
    cleanup_processes()
    sys.exit(0)

def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Start all microservices or a specific service",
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
    
    # Register signal handler for graceful shutdown
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Determine which services to start
    if args.service:
        services_to_start = [args.service]
    else:
        services_to_start = list(SERVICES.keys())
    
    print("=" * 60)
    print("Starting Microservices")
    print("=" * 60)
    print()
    
    # Start all services
    for service_name in services_to_start:
        port = args.port if args.service == service_name else None
        start_service(service_name, port)
        time.sleep(1)  # Small delay between starts
    
    print("=" * 60)
    print("All services started!")
    print("=" * 60)
    print()
    print("Services running:")
    for service_name in services_to_start:
        service_config = SERVICES[service_name]
        port = args.port if args.service == service_name else service_config["port"]
        print(f"  - {service_config['name']}: http://localhost:{port}")
    print()
    print("Press Ctrl+C to stop all services")
    print()
    
    # Wait for all processes
    try:
        process_exit_times = {}  # Track when processes exit to detect rapid restarts
        while True:
            # Check if any process has died
            for i, process_info in enumerate(processes):
                process = process_info['process']
                service_name = process_info['name']
                
                try:
                    returncode = process.poll()
                    if returncode is not None:
                        # Process has exited
                        current_time = time.time()
                        last_exit_time = process_exit_times.get(service_name, 0)
                        
                        # If process exited very recently (within 2 seconds), it might be a reload
                        # Uvicorn reloader can cause brief process restarts
                        time_since_last_exit = current_time - last_exit_time
                        
                        if time_since_last_exit < 2.0 and returncode in (0, 2):
                            # Likely a reload - just log and continue monitoring
                            print(f"[{service_name}] Process restarted (likely reload), continuing...")
                            process_exit_times[service_name] = current_time
                            continue
                        
                        # Process exited - this is a real problem
                        process_exit_times[service_name] = current_time
                        print(f"\n{'='*60}")
                        print(f"ERROR: {service_name} (PID {process.pid}) exited with code {returncode}")
                        print(f"{'='*60}")
                        
                        # Try to get any remaining output (with timeout to avoid hanging)
                        try:
                            if process.stdout and not process.stdout.closed:
                                if sys.platform != 'win32':
                                    # Unix: use select for non-blocking read
                                    if select.select([process.stdout], [], [], 0.1)[0]:
                                        remaining_stdout = process.stdout.read(4096)  # Read limited amount
                                        if remaining_stdout:
                                            print(f"[{service_name}] Final STDOUT:")
                                            print(remaining_stdout[:1000])  # Limit output
                                else:
                                    # Windows: just try to read a small amount (non-blocking not available)
                                    try:
                                        # On Windows, we can't easily do non-blocking reads
                                        # Just skip reading to avoid hanging
                                        pass
                                    except Exception:
                                        pass
                        except Exception:
                            # Ignore errors reading stdout
                            pass
                        
                        try:
                            if process.stderr and not process.stderr.closed:
                                if sys.platform != 'win32':
                                    if select.select([process.stderr], [], [], 0.1)[0]:
                                        remaining_stderr = process.stderr.read(4096)
                                        if remaining_stderr:
                                            print(f"[{service_name}] Final STDERR:")
                                            print(remaining_stderr[:1000])
                                else:
                                    # Windows: skip to avoid hanging
                                    pass
                        except Exception:
                            # Ignore errors reading stderr
                            pass
                        
                        print(f"{'='*60}\n")
                        cleanup_processes()
                        sys.exit(1)
                except Exception as e:
                    # Handle any errors in process monitoring gracefully
                    # Don't crash the entire script if there's an issue checking one process
                    print(f"[{service_name}] Error checking process status: {e}")
                    continue
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        cleanup_processes()

if __name__ == "__main__":
    main()

