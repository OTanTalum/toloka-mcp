import unittest
from unittest.mock import patch, call
import kit


class WindowsLogin(unittest.TestCase):
    def run_command(self, *arguments, platform="win32"):
        with patch("kit.sys.argv", ["kit.py", *arguments]), patch("kit.sys.platform", platform), \
                patch("kit.subprocess.run"), patch("kit.browse", side_effect=["signed_in", [{"status":"ok"}]]) as browse:
            kit.main()
            return browse.call_args_list

    def test_defaults(self):
        for arguments in (["setup"], ["login"], ["login","toloka"]):
            self.assertEqual(self.run_command(*arguments), [
                call([], login=True, logout=False, terminal=True), call([],probe=True)])

    def test_manual_and_mac(self):
        self.assertFalse(self.run_command("login","toloka","--browser")[0].kwargs["terminal"])
        self.assertFalse(self.run_command("login", platform="darwin")[0].kwargs["terminal"])
        self.assertTrue(self.run_command("login","--terminal",platform="darwin")[0].kwargs["terminal"])

    def test_utp(self):
        with patch("toloka_mcp.trackers.utopia.MARKER") as marker, patch("toloka_mcp.trackers.utp_web.credential") as login:
            marker.exists.return_value = False
            self.run_command("login","utp")
            self.run_command("login","utp","--terminal")
            self.run_command("login","utp","--browser")
            self.assertEqual(login.call_args_list, [call("login",manual=False),
                             call("login",manual=False),call("login",manual=True)])
