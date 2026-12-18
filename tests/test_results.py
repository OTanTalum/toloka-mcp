import unittest
from unittest.mock import patch
from bs4 import BeautifulSoup
from toloka_mcp.presentation.results import finish,metadata,HEADERS
import server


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
        self.assertEqual(len(data["rows"][0]),7)

    @patch("server.LOCAL",True)
    @patch("server.local_results",return_value=[{"status":"ok","topics":[dict(title="Show (2022) S02 720p",url="https://utp.to/torrents/4",tracker="UTP")]}])
    def test_series(self,browse):
        result=server.search_series("Show")
        self.assertIn("UTP | Show · S02 | 2022 | 720p",result["summary"])
        self.assertEqual(result["summary"].splitlines()[0],finish({},[])["summary"].splitlines()[0])
