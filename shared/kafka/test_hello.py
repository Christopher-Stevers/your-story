"""
Hello world test for shared/kafka package.
"""
def test_hello_world():
    """Simple hello world test"""
    from shared.kafka import get_producer, get_consumer
    # Just test that imports work
    assert callable(get_producer)
    assert callable(get_consumer)
    print("Hello from shared/kafka!")

if __name__ == "__main__":
    test_hello_world()
    print("✓ shared/kafka hello world test passed")

