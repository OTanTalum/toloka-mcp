import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
import httpx
from toloka_mcp.trackers import utopia
import server


class Utp(unittest.TestCase):
    def test_fields(self):
        def respond(req):
            self.assertEqual(req.url.path, "/api/torrents/filter")
            self.assertEqual(req.url.params["name"],"Фонтан")
            self.assertNotIn("secret", str(req.url))
            attrs = dict(name="The Fountain 2006 2160p",size=123,seeders=0,
                         created_at="2026-12-21T23:30:15.000000Z",
                         details_link="https://utp.to/torrents/42?token=secret",
                         download_link="secret",description="secret")
            return httpx.Response(200,json={"data":[{"attributes":attrs}]})
        with httpx.Client(transport=httpx.MockTransport(respond)) as c:
            page = utopia.request(c,"Фонтан")
        self.assertNotIn("secret",str(page))
        self.assertEqual(page["topics"][0]["seeders"],0)
        self.assertEqual(page["topics"][0]["added_on"],"2026-12-21")
        self.assertEqual(page["topics"][0]["url"],"https://utp.to/torrents/42")

    @patch("toloka_mcp.trackers.utopia.keyring")
    @patch("toloka_mcp.trackers.utopia.hidden",return_value="dummy")
    @patch("toloka_mcp.trackers.utopia.request")
    def test_key(self,request,hidden,store):
        with TemporaryDirectory() as root, patch("toloka_mcp.trackers.utopia.MARKER",Path(root)/"enabled"):
            request.return_value={"status":"login_required"}
            with self.assertRaises(SystemExit):
                utopia.credential("login")
            store.set_password.assert_not_called()
            request.return_value={"status":"ok"}
            utopia.credential("login")
            self.assertEqual(utopia.MARKER.read_bytes(),b"api")
            store.set_password.assert_called_once_with(utopia.SERVICE,"api","dummy")
            utopia.credential("logout")
            self.assertFalse(utopia.MARKER.exists())
            store.delete_password.assert_called_once()

    @patch("toloka_mcp.presentation.results.lookup",new=lambda key: None)
    @patch("server.LOCAL",True)
    @patch("toloka_mcp.trackers.utopia.MARKER")
    @patch("toloka_mcp.trackers.local_search.browse")
    @patch("toloka_mcp.trackers.utopia.browse")
    @patch("toloka_mcp.trackers.mazepa.browse",return_value=[{"status":"ok","topics":[]}])
    def test_combined(self,mazepa,utp,toloka,marker):
        def result(url):
            return [{"status":"ok","topics":[dict(title="Hope (2026) 1080p",url=url)]}]
        utp.return_value=result("https://utp.to/torrents/11")
        toloka.return_value=result("https://toloka.to/t11")
        film=server.Movie(title="Hope",year=2026)
        data=server.search_movies([film])
        self.assertEqual(len(data["films"][0]["variants"]),2)
        self.assertIn("UTP",data["summary"])
        self.assertIn("Toloka",data["summary"])
        toloka.reset_mock()
        server.search("Hope",tracker="utp")
        toloka.assert_not_called()
        toloka.side_effect=RuntimeError("private")
        data=server.search_movies([film])
        self.assertIn("tracker_unavailable",data["summary"])
        self.assertNotIn("private",str(data))
        self.assertIn("utp.to",data["summary"])
        marker.exists.return_value=False
        utp.reset_mock()
        server.search("Hope")
        utp.assert_not_called()


class BrowserUtp(unittest.TestCase):
    def test_links(self):
        from toloka_mcp.trackers.utp_web import topics
        rows = topics("""<nav><a href="/torrents/8">other</a></nav>
        <table><tr><td><a href="/torrents/42?private=1">Hope (2026)</a></td>
        <td>1.5 GiB</td><td class="seeders">0</td>
        <td class="torrent-search--list__age"><time datetime="2026-12-21 23:30:15">2 days ago</time></td></tr></table>
        <a href="/torrents/42">Hope</a>
        <a href="https://example.org/torrents/6">offsite</a>
        <a href="/torrents/42/download">private</a>""")
        self.assertEqual(rows,[dict(title="Hope (2026)",url="https://utp.to/torrents/42",
                                    tracker="UTP",size=1610612736,seeders=0,added_on="2026-12-21")])

    def test_browser_dispatch(self):
        with TemporaryDirectory() as root, patch("toloka_mcp.trackers.utopia.MARKER",Path(root)/"enabled"):
            utopia.MARKER.write_text("browser")
            with patch("toloka_mcp.trackers.utp_web.browse",return_value=[]) as search:
                utopia.browse(["Hope"])
                search.assert_called_once_with(["Hope"])

    def test_denied(self):
        from unittest.mock import MagicMock
        from toloka_mcp.trackers.utp_web import visit,fill_login,Error
        page = MagicMock()
        page.url = "https://utp.to/login"
        self.assertEqual(visit(page,"Hope")["status"],"login_required")
        page.url = "https://example.org/login"
        self.assertFalse(fill_login(page,"test","dummy"))
        page.url = "https://utp.to/torrents"
        page.title.return_value = "UTP"
        page.locator.return_value.count.return_value = 0
        page.wait_for_function.side_effect = Error("timeout")
        self.assertEqual(visit(page,"Hope")["status"],"filter_unconfirmed")

    def test_terminal_login_no_window(self):
        from toloka_mcp.trackers import utp_web
        events = []
        with TemporaryDirectory() as root, patch("toloka_mcp.trackers.utp_web.MARKER",Path(root)/"mode"), \
                patch("builtins.input",side_effect=lambda _: events.append("user") or "example"), \
                patch("toloka_mcp.trackers.utp_web.hidden",side_effect=lambda _: events.append("password") or "dummy"), \
                patch("toloka_mcp.trackers.utp_web.browser") as browser, patch("toloka_mcp.trackers.utp_web.fill_login",return_value=True), \
                patch("toloka_mcp.trackers.utp_web.visit",return_value={"status":"ok"}):
            from unittest.mock import MagicMock
            browser.side_effect = lambda headless: events.append(headless) or MagicMock()
            utp_web.credential("login")
            self.assertEqual(events,["user","password",True,True])
            self.assertEqual(utp_web.MARKER.read_text(),"browser")
