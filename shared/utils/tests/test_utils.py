"""
Test shared utilities package.
"""
import pytest
from shared.utils import get_root_dir, load_env
from pathlib import Path


def test_get_root_dir():
    """Test that get_root_dir returns the correct path"""
    root = get_root_dir()
    assert isinstance(root, Path)
    assert root.exists()
    # Should contain docker-compose.yml at root
    assert (root / "docker-compose.yml").exists()


def test_load_env():
    """Test that load_env can be called without errors"""
    # Should not raise
    load_env()

