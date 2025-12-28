"""
Hello world test for content-indexing service.
"""
def test_hello_world():
    """Simple hello world test"""
    import sys
    from pathlib import Path
    # Add root directory to Python path so shared modules can be imported
    root_dir = Path(__file__).parent.parent.parent.parent
    sys.path.insert(0, str(root_dir))
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from server import app
    assert app is not None
    print("Hello from content-indexing service!")

if __name__ == "__main__":
    test_hello_world()
    print("✓ content-indexing hello world test passed")

