"""Offline MCP handshake using the same command as the installed client."""
import asyncio
import os
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from kit import config


async def check():
    params = StdioServerParameters(**config(), env=dict(os.environ,TOLOKA_CHECK_UPDATES="0"))
    async with stdio_client(params) as streams:
        async with ClientSession(*streams) as client:
            await client.initialize()
            names = {x.name for x in (await client.list_tools()).tools}
            assert names == {"auth_toloka","auth_utp","search_movies","export_catalog","search_series","search_by_actor","search","search_by_director","get_latest","get_categories","tracker_search_link"}
            result = await client.call_tool("tracker_search_link",{"query":"Кобзар"})
            assert not result.isError and "tracker.php" in str(result)
            assert result.content[0].text.startswith("| Трекер | Назва | Рік | Додано | Якість | Розмір, ГБ | IMDb | Посилання |")
            assert result.content[0].text == result.structuredContent["summary"]
            print("stdio OK", sorted(names))


if __name__ == "__main__":
    asyncio.run(check())
