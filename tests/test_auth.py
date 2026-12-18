import unittest
from unittest.mock import patch,MagicMock
from playwright.sync_api import Error
from toloka_mcp.trackers.auth_status import browser_error
from toloka_mcp.trackers.local_search import session_state
import kit
from toloka_mcp.trackers import utp_web
from toloka_mcp.search.public_cache import PublicCache


class Access(unittest.TestCase):
    def test_check_before_password(self):
        page = MagicMock()
        page.url = "https://utp.to/login"
        page.title.return_value = "Just a moment..."
        self.assertEqual(utp_web.visit(page)["status"],"browser_check_required")

    def test_busy(self):
        self.assertEqual(browser_error(Error("ProcessSingleton failed")),"profile_busy")

    def test_movie_title(self):
        self.assertEqual(session_state('<a href="/t32">Вихід (2020)</a><a href="/login.php">Вхід</a>'),"login_required")

    @patch("toloka_mcp.trackers.utopia.web_mode",return_value=True)
    @patch("toloka_mcp.trackers.utopia.MARKER")
    @patch("toloka_mcp.trackers.utp_web.probe",return_value="ok")
    @patch("kit.browse",return_value=[{"status":"profile_busy"}])
    def test_independent(self,browse,credential,marker,mode):
        with self.assertRaises(SystemExit):
            kit.check_both(True)
        credential.assert_called_once_with()
        browse.assert_called_once_with([],probe=True)

    @patch("toloka_mcp.search.public_cache.monotonic")
    def test_expiry(self,clock):
        cache = PublicCache(1,60)
        clock.return_value=0
        cache.put("one",1)
        cache.put("two",2)
        cache.put("error",None)
        self.assertIsNone(cache.get("one"))
        self.assertEqual(cache.get("two"),2)
        clock.return_value=61
        self.assertIsNone(cache.get("two"))
