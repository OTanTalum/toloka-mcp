import unittest
from unittest.mock import patch
from bs4 import BeautifulSoup
from toloka_mcp.presentation.results import finish,metadata,HEADERS
import server
import httpx


class Tables(unittest.TestCase):
    def test_metadata(self):
        html = '<tr><td>1,5 GiB</td><td><a href="https://www.imdb.com/title/tt0414993/">IMDb</a></td></tr>'
        self.assertEqual(metadata(BeautifulSoup(html,"html.parser")),dict(size=1610612736,imdb="tt0414993"))

    @patch("toloka_mcp.presentation.results.lookup",return_value=7.1)
    def test_common_rating(self,lookup):
        film = dict(title="The Fountain",year=2006)
        t = dict(title="The Fountain (2006) 1080p",size=4990000000,url="https://toloka.to/t42")
        data = finish({},[(t,film),(dict(t,imdb="tt0414993",tracker="UTP"),film)])
        lookup.assert_called_once_with(("tt0414993","","","movie"))
        self.assertEqual(data["summary"].count("4,99 | 7,1"),2)
        self.assertEqual(data["summary"].splitlines()[0],"| "+" | ".join(HEADERS)+" |")

    @patch("server.read",return_value=[dict(title="A | B",url="https://toloka.to/t2")])
    def test_rss(self,read):
        data=server.get_latest()
        self.assertIn(r"A \| B | — | — | — | —",data["summary"])
        self.assertIsNone(data["rows"][0]["added_on"])

    def test_rss_publication_date(self):
        rss = """<rss><channel><item><title>Example</title><link>https://toloka.to/t2</link>
        <pubDate>Mon, 21 Dec 2026 23:10:00 +0200</pubDate></item></channel></rss>"""
        response = httpx.Response(200, text=rss, request=httpx.Request("GET", "https://toloka.to/rss.php"))
        with patch.dict(server.cache, clear=True), patch("server.httpx.get", return_value=response):
            data = server.get_latest()
        self.assertEqual(data["rows"][0]["added_on"], "2026-12-21")
        self.assertIn("| 2026-12-21 |", data["summary"])

    @patch("server.LOCAL",True)
    @patch("server.local_results",return_value=[{"status":"ok","topics":[dict(title="Show (2022) S02 720p",url="https://utp.to/torrents/4",tracker="UTP")]}])
    def test_series(self,browse):
        result=server.search_series("Show")
        self.assertIn("UTP | Show · S02 | 2022 | — | 720p",result["summary"])
        self.assertEqual(result["summary"].splitlines()[0],finish({},[])["summary"].splitlines()[0])
