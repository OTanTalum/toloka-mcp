import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from toloka_mcp import cli


class Installer(unittest.TestCase):
    def test_skill_updates(self):
        with TemporaryDirectory() as tmp,patch.object(Path,"home",return_value=Path(tmp)):
            path = Path(tmp)/".agents"/"skills"/"auth-utp"/"SKILL.md"
            path.parent.mkdir(parents=True)
            path.write_text("other")
            cli.skills()
            self.assertEqual(path.read_text(),"other")
            installed=path.parents[1]/"auth-toloka"/"SKILL.md"
            self.assertIn("auth_toloka",installed.read_text(encoding="utf8"))
            installed.write_text("local")
            cli.skills()
            self.assertEqual(installed.read_text(),"local")

    @patch("toloka_mcp.cli.questionary.checkbox")
    @patch("toloka_mcp.cli.run",return_value=0)
    @patch("toloka_mcp.cli.subprocess.call",return_value=0)
    def test_setup(self,process,run,check):
        check.return_value.ask.return_value=[]
        self.assertEqual(cli.setup(),0)
        process.assert_not_called()
        check.return_value.ask.return_value=["toloka","utp"]
        with patch("toloka_mcp.cli.login") as login:
            self.assertEqual(cli.setup(),0)
            login.assert_not_called()
        process.assert_called_once()
