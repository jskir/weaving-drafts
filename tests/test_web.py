import unittest

from fastapi.testclient import TestClient

from weaving.web import create_app


class WebTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app(), base_url="http://127.0.0.1")

    def test_edit_and_undo(self):
        response = self.client.post("/api/operations/set_end", json={"end": 1, "shaft": 4})
        self.assertEqual(response.json()["draft"]["threading"][0], 4)
        self.assertTrue(response.json()["can_undo"])
        response = self.client.post("/api/undo")
        self.assertEqual(response.json()["draft"]["threading"][0], 1)

    def test_bad_request_explains_why(self):
        response = self.client.post("/api/operations/set_end", json={"end": 1, "shaft": 9})
        self.assertEqual(response.status_code, 400)
        self.assertIn("shaft", response.json()["detail"])

    def test_serves_page_and_rejects_foreign_hosts(self):
        self.assertIn("Weaving draft", self.client.get("/").text)
        response = self.client.get("/api/draft", headers={"host": "example.com"})
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
