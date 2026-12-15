import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
import httpx
import utopia
import server


class Utp(unittest.TestCase):
    def test_fields(self):
        def respond(req):
            self.assertEqual(req.url.path, "/api/torrents/filter")
            self.assertEqual(req.url.params["name"],"Фонтан")
            self.assertNotIn("secret", str(req.url))
            attrs = dict(name="The Fountain 2006 2160p",size=123,seeders=0,
                         details_link="https://utp.to/torrents/42?token=secret",
                         download_link="secret",description="secret")
            return httpx.Response(200,json={"data":[{"attributes":attrs}]})
        with httpx.Client(transport=httpx.MockTransport(respond)) as c:
            page = utopia.request(c,"Фонтан")
        self.assertNotIn("secret",str(page))
        self.assertEqual(page["topics"][0]["seeders"],0)
        self.assertEqual(page["topics"][0]["url"],"https://utp.to/torrents/42")

    @patch("utopia.keyring")
    @patch("utopia.hidden",return_value="dummy")
    @patch("utopia.request")
    def test_key(self,request,hidden,store):
        with TemporaryDirectory() as root, patch("utopia.MARKER",Path(root)/"enabled"):
            request.return_value={"status":"login_required"}
            with self.assertRaises(SystemExit):
                utopia.credential("login")
            store.set_password.assert_not_called()
            request.return_value={"status":"ok"}
            utopia.credential("login")
            self.assertEqual(utopia.MARKER.read_bytes(),b"")
            store.set_password.assert_called_once_with(utopia.SERVICE,"api","dummy")
            utopia.credential("logout")
            self.assertFalse(utopia.MARKER.exists())
            store.delete_password.assert_called_once()

    @patch("server.LOCAL",True)
    @patch("utopia.MARKER")
    @patch("local_search.browse")
    @patch("utopia.browse")
    def test_combined(self,utp,toloka,marker):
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
