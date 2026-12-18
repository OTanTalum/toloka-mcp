import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import httpx
import server
from toloka_mcp import updates as u


class Updates(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(u, "CACHE", Path(root)/"cache"))
        self.enterContext(patch.object(u, "installed", return_value="1.9.0"))
        self.enterContext(patch.dict(os.environ, TOLOKA_CHECK_UPDATES="1"))
        self.get = self.enterContext(patch.object(u.httpx, "get"))
        self.release()

    def release(self, tag="v1.10.0", status=200, **kwargs):
        self.get.return_value = httpx.Response(status, request=httpx.Request("GET", u.API),
                                               json=dict(tag_name=tag, **kwargs))

    def test_cache(self):
        self.assertIn("1.10.0", u.check())
        self.assertIn("1.10.0", u.check())
        self.get.assert_called_once()
        with patch.object(u, "time", return_value=u.time()+901):
            self.assertIn("1.10.0", u.check())
        self.assertEqual(self.get.call_count, 2)

    def test_skip(self):
        for tag in ("1.9.0", "v1.8.2", "v2.0.0-rc1", "2.0.0\nBAD"):
            self.release(tag)
            self.assertNotIn(u.RELEASES, u.check(force=True))
        for flags in (dict(draft=True), dict(prerelease=True)):
            self.release(**flags)
            self.assertNotIn(u.RELEASES, u.check(force=True))

    def test_offline(self):
        self.get.side_effect = httpx.ConnectTimeout("offline")
        self.assertEqual(u.check(), "")
        self.assertIn("Не вдалося", u.check(force=True))

    def test_disabled_and_manual(self):
        os.environ["TOLOKA_CHECK_UPDATES"] = "0"
        self.assertEqual(u.check(), "")
        self.get.assert_not_called()
        self.release(status=404)
        self.assertIn("ще немає", u.check(force=True))
        self.release()
        self.assertIn(u.RELEASES, u.check(force=True))

    async def test_notice_once(self):
        with patch.object(server, "updates", u.StartupNotice()):
            server.updates._load()
            for expected in (1, 0):
                result = await server.mcp.call_tool("tracker_search_link", {"query":"Hope"})
                self.assertEqual(result.content[0].text.count(u.RELEASES), expected)
