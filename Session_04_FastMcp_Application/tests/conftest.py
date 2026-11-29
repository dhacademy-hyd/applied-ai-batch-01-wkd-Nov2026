"""Always use dummy configuration and mocked provider responses in the test suite."""
import os
os.environ["OPENROUTER_API_KEY"] = "test-key-not-a-real-secret"
os.environ["OPENROUTER_MODEL"] = "test/model"

