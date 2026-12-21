import unittest
from unittest.mock import patch
import server

HEADER = "| Трекер | Назва | Рік | Додано | Якість | Розмір, ГБ | IMDb | Посилання |"
FIELDS = {"tracker","title","year","added_on","quality","size_gb","imdb_rating","url"}


class MCPTableTests(unittest.IsolatedAsyncioTestCase):
    def check_table(self, response):
        self.assertFalse(response.isError)
        self.assertEqual(len(response.content),1)
        lines = response.content[0].text.splitlines()
        self.assertEqual(lines[0],HEADER)
        self.assertEqual(lines[1],"|---|---|---:|---|---|---:|---:|---|")
        data = response.structuredContent
        self.assertEqual(data["summary"],response.content[0].text)
        self.assertEqual(len(data["rows"]),sum(line.startswith("| ") for line in lines[2:]))
        for row in data["rows"]:
            self.assertEqual(set(row),FIELDS)
        return data

    async def test_all_tools(self):
        tools = {tool.name:tool for tool in await server.mcp.list_tools()}
        cases = {
            "search":{"query":"Hope"},
            "search_movies":{"movies":[{"title":"Hope","year":2026}]},
            "search_series":{"title":"Hope","season":2},
            "search_by_actor":{"actor":"Test"},
            "search_by_director":{"director":"Test"},
            "export_catalog":{"name":"Test","open_browser":False},
            "get_latest":{}, "get_categories":{},
            "tracker_search_link":{"query":"Hope | test"},
        }
        self.assertEqual(set(tools),set(cases) | {"auth_toloka","auth_utp"})
        topic = dict(title="Hope (2026) 1080p",url="https://toloka.to/t11",added_on="2026-12-21")
        with patch("server.LOCAL",True), patch("server.read") as read, \
                patch("server.local_results") as pages, patch("server.films") as films, \
                patch("server.enrich"), patch("server.export",return_value={"path":"test.html"}), \
                patch("toloka_mcp.presentation.results.lookup",return_value=7.2):
            for name,params in cases.items():
                with self.subTest(name=name):
                    self.assertEqual(tools[name].outputSchema,tools["search"].outputSchema)
                    read.return_value = [topic] if name=="get_latest" else [{"title":"Фільми","url":"https://toloka.to/f1"}]
                    films.return_value = {"films":[dict(title="Hope",query="Hope",year="2026")]}
                    item = dict(topic,title="Hope (2026) S02 1080p") if name=="search_series" else topic
                    pages.return_value = [dict(status="ok",topics=[item])]
                    data = self.check_table(await server.mcp.call_tool(name,params))
                    self.assertEqual(len(data["rows"]),1)
                    self.assertIn("[Відкрити](",data["summary"])
                    added_on = None if name in {"get_categories", "tracker_search_link"} else "2026-12-21"
                    self.assertEqual(data["rows"][0]["added_on"], added_on)
                    self.assertIn(f" | {added_on or '—'} | ", data["summary"])

    async def test_empty_and_ambiguous(self):
        with patch("server.films",return_value={"candidates":[{"label":"A","id":"Q1"}]}):
            data = self.check_table(await server.mcp.call_tool("search_by_actor",{"actor":"A"}))
            self.assertEqual(data["rows"],[])
            self.assertIn("Q1",data["summary"])
        with patch("server.LOCAL",True), patch("server.local_results",return_value=[
                {"topics":[],"errors":["UTP · login_required"]}]):
            data = self.check_table(await server.mcp.call_tool("search",{"query":"Hope"}))
            self.assertIn("login_required",data["summary"])

    async def test_source_failure(self):
        with patch("server.read",side_effect=ValueError("Сервіс недоступний")):
            response = await server.mcp.call_tool("get_latest",{})
            self.assertTrue(response.isError)
            self.assertEqual(response.content[0].text.splitlines()[0],HEADER)
            self.assertIn("Сервіс недоступний",response.content[0].text)
