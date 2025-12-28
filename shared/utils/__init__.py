"""
Shared utilities package for microservices.

Provides common utility functions for environment variable loading,
path resolution, and other shared functionality.
"""
from pathlib import Path
from dotenv import load_dotenv
import os

# Cache the root directory
_ROOT_DIR = None

def get_root_dir() -> Path:
    """
    Get the root directory of the monorepo.
    
    The root directory is determined by finding the directory that contains
    the docker-compose.yml file or the shared/ directory.
    
    Returns:
        Path: The root directory path
        
    Example:
        >>> root = get_root_dir()
        >>> env_path = root / '.env'
    """
    global _ROOT_DIR
    if _ROOT_DIR is None:
        # Start from this file's location and walk up to find root
        current = Path(__file__).resolve()
        while current != current.parent:
            # Check for docker-compose.yml or shared/ directory as root markers
            if (current / 'docker-compose.yml').exists() or (current / 'shared').exists():
                _ROOT_DIR = current
                break
            current = current.parent
        else:
            # Fallback: assume parent of shared/ is root
            _ROOT_DIR = Path(__file__).resolve().parent.parent
    
    return _ROOT_DIR

def load_env(override: bool = False) -> None:
    """
    Load environment variables from the root .env file.
    
    This function loads environment variables from the .env file located
    in the root directory of the monorepo.
    
    Args:
        override: If True, override existing environment variables.
                 If False, only set variables that don't already exist.
    
    Example:
        >>> from shared.utils import load_env
        >>> load_env()
        >>> api_key = os.getenv("OPENAI_API_KEY")
    """
    root_dir = get_root_dir()
    env_path = root_dir / '.env'
    
    if env_path.exists():
        load_dotenv(env_path, override=override)
    else:
        # Don't fail if .env doesn't exist, just warn
        print(f"Warning: .env file not found at {env_path}")

# Auto-load environment on import
load_env()
