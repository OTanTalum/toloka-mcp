import unittest
from unittest.mock import patch
from starlette.applications import Starlette
from starlette.routing import Route
from starlette.testclient import TestClient
from transfer import upload, import_search_results, inbox


class Handoff(unittest.TestCase):
    def setUp(self):
        inbox.entries.clear()
        self.client = TestClient(Starlette(routes=[Route("/results",upload,methods=["POST"])]))

    def submit(self, title):
        data = {"pages":[{"query":"test","topics":[{"id":"123","title":title}],"limited":False}]}
        return self.client.post("/results",json=data).json()["code"]

    def test_isolated_and_single_use(self):
        a,b = self.submit("one"),self.submit("two")
        self.assertNotEqual(a,b)
        self.assertEqual(import_search_results(b)[0]["topics"][0]["title"],"two")
        self.assertRaises(ValueError,import_search_results,b)
        self.assertEqual(import_search_results(a)[0]["topics"],[{"title":"one","url":"https://toloka.to/t123"}])

    def test_expiry(self):
        with patch("transfer.monotonic",return_value=0):
            code = self.submit("one")
        with patch("transfer.monotonic",return_value=181):
            self.assertRaises(ValueError,import_search_results,code)

    def test_invalid(self):
        for data in [{"pages":[]},{"pages":[{"query":"test","topics":[],"limited":False,"cookie":"bad"}]}]:
            self.assertEqual(self.client.post("/results",json=data).status_code,400)
        self.assertEqual(self.client.post("/results",json={"data":"x"*65536}).status_code,413)
