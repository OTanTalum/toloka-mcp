import unittest
from unittest.mock import patch
import server
from catalog import director_query, lookup


class Chat(unittest.TestCase):
    def test_names(self):
        for q in ["по аранофскі","Знайди всі фільми Аронофскі","Даррена Аронофського","Aronofsky"]:
            self.assertEqual(director_query(q),"Q192762")
            self.assertEqual(lookup(q)[0]["id"],"Q192762")
        self.assertIsNone(director_query("Чорний лебідь"))

    @patch("server.films")
    @patch("server.local_results")
    def test_modes(self, browser, films):
        films.side_effect = lambda _: {"films":[{"query":"Фонтан","year":"2006"}]}
        browser.return_value = [{"status":"ok","topics":[{"title":"Фонтан (2006)"}]}]
        with patch("server.LOCAL",False):
            self.assertFalse(server.search("по Аранофскі")["tracker_checked"])
            browser.assert_not_called()
        with patch("server.LOCAL",True):
            self.assertTrue(server.search("Аронофскі")["tracker_checked"])
            self.assertEqual(server.search("Фонтан")["topics"][0]["title"],"Фонтан (2006)")
