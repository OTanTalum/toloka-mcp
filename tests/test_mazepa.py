import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
import httpx
from toloka_mcp.trackers import mazepa
import server

URL = "https://mazepa.to/topic-chornyj-lebid-black-swan-2010-web-dl-1080p-t=2569.html"


class Mazepa(unittest.TestCase):
    def test_index(self):
        def reply(req):
            if req.url.path == "/sitemap.xml":
                data = "<sitemapindex><sitemap><loc>https://mazepa.to/sitemap/sitemap_dynamic.xml</loc></sitemap></sitemapindex>"
            else:
                data = f"<urlset><url><loc>{URL}</loc></url><url><loc>https://example.org/</loc></url></urlset>"
            return httpx.Response(200,text=data)
        with TemporaryDirectory() as root, patch("toloka_mcp.trackers.mazepa.CACHE",Path(root)/"index"):
            with httpx.Client(transport=httpx.MockTransport(reply)) as client:
                self.assertEqual(mazepa.index(client),[URL])
            self.assertEqual(mazepa.index(None),[URL])

    @patch("toloka_mcp.presentation.results.lookup",new=lambda key: None)
    @patch("server.LOCAL",False)
    @patch("toloka_mcp.trackers.mazepa.index",return_value=[URL])
    @patch("toloka_mcp.trackers.mazepa.title",return_value={"title":"Чорний лебідь / Black Swan (2010) WEB-DL 1080p Ukr"})
    def test_search(self,title,index):
        cache = patch("toloka_mcp.trackers.mazepa.TITLES",mazepa.PublicCache(10,900))
        cache.start()
        self.addCleanup(cache.stop)
        film = server.Movie(title="Black Swan",alternate="Чорний лебідь",year=2010)
        result = server.search_movies([film],tracker="mazepa")
        title.assert_called_once()
        self.assertIn("Mazepa | Чорний лебідь / Black Swan | 2010 | — | 1080p",result["summary"])
        self.assertEqual(len(result["films"][0]["variants"]),1)
        again = server.search_movies([film],tracker="mazepa")
        self.assertEqual(again,result)
        title.assert_called_once()
        mazepa.TITLES = mazepa.PublicCache(10,900)
        title.side_effect = ValueError()
        self.assertEqual(server.search_movies([film],tracker="mazepa")["films"][0]["variants"],[])
        self.assertEqual(server.search("Чорний лебідь",tracker="mazepa")["topics"][0]["evidence"],"sitemap_only")
