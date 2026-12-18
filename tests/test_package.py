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

    @patch("importlib.metadata.distribution")
    def test_uvx_registry(self,dist):
        import kit
        dist.return_value.read_text.return_value=None
        dist.return_value.version="1.0.0"
        self.assertEqual(kit.uvx_config("uvx"),dict(command="uvx",args=["toloka-mcp@1.0.0","serve"]))

    @patch("importlib.metadata.distribution")
    def test_uvx_wheel(self,dist):
        import kit,json
        with TemporaryDirectory() as tmp,patch.object(Path,"home",return_value=Path(tmp)):
            wheel = Path(tmp)/"від користувача"/"example.whl"
            wheel.parent.mkdir()
            wheel.write_bytes(b"wheel")
            dist.return_value.read_text.return_value=json.dumps({"url":wheel.as_uri()})
            cfg=kit.uvx_config("uvx")
            wheel.unlink()
            copied=next((Path(tmp)/".toloka-mcp"/"packages").glob("*/*.whl"))
            self.assertEqual(copied.read_bytes(),b"wheel")
            self.assertEqual(cfg["args"],["--from",copied.as_uri(),"toloka-mcp","serve"])
