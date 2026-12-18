import unittest
from toloka_mcp.search.releases import describe, group, series_page
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from toloka_mcp.presentation import gallery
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
        with TemporaryDirectory() as tmp,patch("toloka_mcp.presentation.gallery.Path.home",return_value=Path(tmp)):
            path=gallery.export("</script><img>",[],False)["path"]
            self.assertNotIn("</script><img>",Path(path).read_text(encoding="utf8"))

    def test_windows_fallback(self):
        with TemporaryDirectory() as tmp, patch("kit.shutil.which",return_value=None), patch.dict("os.environ",LOCALAPPDATA=tmp):
            path=Path(tmp)/"Microsoft/WinGet/Packages/OpenAI.Codex_test/codex-x86_64-pc-windows-msvc.exe"
            path.parent.mkdir(parents=True)
            path.touch()
            self.assertEqual(find_codex(),str(path))


class MovieSearch(unittest.TestCase):
    @patch("toloka_mcp.presentation.results.lookup",new=lambda key: None)
    @patch("server.LOCAL", True)
    @patch("server.local_results")
    def test_variants(self, search):
        from server import search_movies, Movie
        topics = [{"title":f"Фонтан / The Fountain (2006) WEB-DL 1080p Ukr {i}",
                   "url":f"https://toloka.to/t{i}"} for i in range(1,8)]
        extra = {"title":"Фонтан (2006) BDRemux 2160p H.265 HDR10+ Ukr Director's Cut",
                 "url":"https://toloka.to/t8"}
        search.return_value = [{"status":"ok","topics":topics},
                               {"status":"ok","topics":[topics[0],extra,dict(extra,title="Фонтан (2013)",url="other")]}]
        data = search_movies([Movie(title="The Fountain",year=2006,alternate="Фонтан")])
        search.assert_called_once_with(["The Fountain","Фонтан"])
        variants = data["films"][0]["variants"]
        self.assertEqual(len(variants),8)
        self.assertEqual(variants[0]["quality"],"4K")
        self.assertIn("BDRemux · HEVC · HDR10+ · Director’s Cut",data["summary"])
        self.assertEqual(data["summary"].count("https://"),8)
        self.assertIn("1080p · WEB-DL",data["summary"])

    @patch("toloka_mcp.presentation.results.lookup",new=lambda key: None)
    @patch("server.LOCAL", True)
    @patch("server.local_results",return_value=[{"status":"login_required"}])
    def test_interrupted(self, search):
        from server import search_movies, Movie
        data = search_movies([Movie(title=t,year=2026) for t in ("Hope","Buddy")])
        self.assertIn("login_required",data["summary"])
        self.assertIn("not_checked",data["summary"])
        self.assertNotIn("Немає точних",data["summary"])
