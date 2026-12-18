import shlex
import unittest
from unittest.mock import patch
import server
import service_auth as auth


class ServiceTools(unittest.IsolatedAsyncioTestCase):
    async def test_service_scope(self):
        tools = {t.name:t for t in await server.mcp.list_tools()}
        for site in auth.SITES:
            name = "auth_"+site
            self.assertEqual(set(tools[name].inputSchema["properties"]),{"action","mode"})
            with patch("server.LOCAL",True), patch("service_auth.probe",return_value="ok") as probe, \
                    patch("service_auth.launch") as launch, patch("toloka_mcp.trackers.utopia.MARKER") as marker:
                marker.exists.return_value=False
                response = await server.mcp.call_tool(name,{})
                self.assertEqual(response.structuredContent["status"],"ok")
                probe.assert_called_once_with(site)
                launch.assert_not_called()
                response = await server.mcp.call_tool(name,{"action":"login"})
                launch.assert_called_once_with(site,"terminal")
                self.assertEqual(response.structuredContent["status"],"pending")

    def test_guest(self):
        with patch("server.LOCAL",False), patch("service_auth.launch") as launch:
            self.assertEqual(server.auth_toloka("login").structuredContent["status"],"local_only")
            self.assertEqual(server.auth_utp("login").structuredContent["status"],"local_only")
            launch.assert_not_called()

    def test_api_unchanged(self):
        with patch("toloka_mcp.trackers.utopia.MARKER"),patch("toloka_mcp.trackers.utopia.web_mode",return_value=False),patch("service_auth.launch") as launch:
            self.assertEqual(auth.authenticate("utp","login","terminal")["status"],"api_configured")
            launch.assert_not_called()

    def test_windows(self):
        with patch("service_auth.sys.platform","win32"),patch("subprocess.CREATE_NEW_CONSOLE",16,create=True), \
                patch("subprocess.Popen") as start:
            auth.launch("toloka","terminal")
            self.assertEqual(start.call_args.args[0][-2:],["toloka","terminal"])
            self.assertEqual(start.call_args.kwargs["creationflags"],16)

    def test_mac(self):
        with patch("service_auth.sys.platform","darwin"), patch("subprocess.run") as start:
            auth.launch("utp","browser")
            self.assertEqual(shlex.split(start.call_args.args[0][-1])[-2:],["utp","browser"])

    def test_manual_fallback(self):
        with patch("service_auth.launch",side_effect=OSError("private")):
            data=auth.authenticate("toloka","login","browser")
            self.assertIn("login toloka --browser",data["message"])
            self.assertNotIn("private",str(data))
