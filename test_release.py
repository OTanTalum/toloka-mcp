import unittest
from releases import describe, group, series_page
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
import gallery
from kit import find_codex


class Releases(unittest.TestCase):
    def test_pi(self):
        rows = [{"title":"Пізнайко (1998) PDF"}]*7+[{"title":"Пі / Pi (1998) BDRip 1080p Eng, sub Ukr/Eng"}]
        page=group({"title":"Пі","year":"1998"},{"status":"ok","topics":rows})
        self.assertEqual(page["matches"],1)
        self.assertEqual(page["best"]["audio"],"Субтитри UKR")

    def test_voice_and_quality(self):
        titles=["Фонтан (2006) 4K Eng Sub Ukr","Фонтан (2006) 4K Ukr","Фонтан (2006) 720p Ukr Dub",
                "The Fountain (2006) BDRemux 1080p Ukr (Dub)", "Фонтан у Вінниці (2013)"]
        out=group({"title":"Фонтан","en":"The Fountain","year":"2006"},
                  {"status":"ok","topics":[{"title":t} for t in titles]})
        self.assertEqual(out["matches"],4)
        self.assertEqual(out["best"]["title"],titles[3])
        self.assertEqual(describe({"title":"2xUkr/Eng"})["audio"],"Аудіо UKR")

    def test_seasons(self):
        page={"status":"ok","topics":[{"title":t} for t in ("А S02E04","А Сезон 1","А Сезони 3-5")]}
        self.assertEqual(list(series_page(page,2)["seasons"]),["2"])

        self.assertEqual(list(series_page(page,4)["seasons"]),["3–5"])

    def test_export(self):
        with TemporaryDirectory() as tmp,patch("gallery.Path.home",return_value=Path(tmp)):
            path=gallery.export("</script><img>",[],False)["path"]
            self.assertNotIn("</script><img>",Path(path).read_text(encoding="utf8"))

    def test_windows_fallback(self):
        with TemporaryDirectory() as tmp, patch("kit.shutil.which",return_value=None), patch.dict("os.environ",LOCALAPPDATA=tmp):
            path=Path(tmp)/"Microsoft/WinGet/Packages/OpenAI.Codex_test/codex-x86_64-pc-windows-msvc.exe"
            path.parent.mkdir(parents=True)
            path.touch()
            self.assertEqual(find_codex(),str(path))
