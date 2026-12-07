import unittest

from app import app, upstream_request


class AppTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_health(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json(), {"status": "ok"})

    def test_greet_escapes_html(self):
        r = self.client.get("/greet?name=<b>x</b>")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"&lt;b&gt;x&lt;/b&gt;", r.data)
        self.assertIn(b"a, b, c", r.data)

    def test_echo(self):
        r = self.client.post("/echo", json={"b": 1, "a": 2})
        self.assertEqual(r.get_json()["keys"], ["a", "b"])

    def test_upstream_request_is_built_not_sent(self):
        p = upstream_request("https://api.example.com/", "/items", "t0k")
        self.assertEqual(p.url, "https://api.example.com/items?v=1")
        self.assertEqual(p.headers["Authorization"], "Bearer t0k")

    def test_upstream_preview_route(self):
        r = self.client.get("/upstream-preview?path=orders")
        self.assertEqual(r.get_json()["url"], "https://api.example.com/orders?v=1")


if __name__ == "__main__":
    unittest.main()
