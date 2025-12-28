"""
Hello world test for shared/db package.
"""
def test_hello_world():
    """Simple hello world test"""
    from shared.db import get_db_connection, init_db
    # Just test that imports work
    assert callable(get_db_connection)
    assert callable(init_db)
    print("Hello from shared/db!")

if __name__ == "__main__":
    test_hello_world()
    print("✓ shared/db hello world test passed")

