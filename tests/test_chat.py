import unittest
from unittest.mock import patch
import server
from toloka_mcp.search.catalog import director_query, lookup


class Chat(unittest.TestCase):
    def test_names(self):
        for q in ["по аранофскі","Знайди всі фільми Аронофскі","Даррена Аронофського","Aronofsky"]:
            self.assertEqual(director_query(q),"Q192762")
            self.assertEqual(lookup(q)[0]["id"],"Q192762")
        self.assertIsNone(director_query("Чорний лебідь"))

    @patch("toloka_mcp.presentation.results.lookup",new=lambda key: None)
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

class Session(unittest.TestCase):
    def test_signed_out(self):
        from toloka_mcp.trackers.local_search import parse
        self.assertEqual(parse('<a href="login.php">Вхід</a>')["status"],"login_required")

    def test_topic_links(self):
        from toloka_mcp.trackers.local_search import parse
        html = """<a href="login.php?logout=true">Вихід</a><table><tr><td>
        <a class="genmed" href="t123">Фонтан (2006)</a>
        <a class="genmed" href="https://example.com/t123">External</a>
        </td></tr></table>"""
        self.assertEqual(parse(html)["topics"],[{"url":"https://toloka.to/t123","title":"Фонтан (2006)"}])

    def test_topic_added_date(self):
        from toloka_mcp.trackers.local_search import parse

        first_cells = '<td></td>' * 2 + '<td><a class="genmed" href="t123">Фонтан (2006)</a></td>'
        first_cells += '<td>2026-12-18</td>' * 9
        for value, expected in (
            ("2026-12-21 23:10", "2026-12-21"),
            ("21.12.2026 23:10", "2026-12-21"),
            ('<time datetime="2026-12-21T23:10:00+02:00">сьогодні</time>', "2026-12-21"),
            ("2026-02-30", None),
        ):
            with self.subTest(value=value):
                html = f'<a href="login.php?logout=true">Вихід</a><table><tr>{first_cells}<td>{value}</td></tr></table>'
                self.assertEqual(parse(html)["topics"][0].get("added_on"), expected)

    def test_session_states(self):
        from toloka_mcp.trackers.local_search import parse, session_state
        self.assertEqual(parse("<title>Loading</title>")["status"], "unexpected_page")
        self.assertEqual(session_state('<input type="password">'), "login_required")
        self.assertEqual(session_state('<a href="login.php?logout=true"></a>'), "signed_in")
