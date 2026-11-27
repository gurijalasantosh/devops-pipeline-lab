import unittest

from app import response_for


class ResponseForTests(unittest.TestCase):
    def test_root_returns_greeting(self):
        status, body = response_for("/")
        self.assertEqual(status, 200)
        self.assertEqual(body, {"message": "Hello from the DevOps lab!"})

    def test_health_endpoint_returns_ok(self):
        status, body = response_for("/healthz")
        self.assertEqual(status, 200)
        self.assertEqual(body, {"status": "ok"})

    def test_unknown_path_returns_not_found(self):
        status, body = response_for("/missing")
        self.assertEqual(status, 404)
        self.assertEqual(body, {"error": "not found"})


if __name__ == "__main__":
    unittest.main()
