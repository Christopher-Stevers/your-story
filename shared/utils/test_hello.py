"""
Hello world test for shared/utils package.
"""
def test_hello_world():
    """Simple hello world test"""
    from shared.utils import get_root_dir, load_env
    root = get_root_dir()
    assert root.exists()
    assert root.is_dir()
    print("Hello from shared/utils!")

if __name__ == "__main__":
    test_hello_world()
    print("✓ shared/utils hello world test passed")

