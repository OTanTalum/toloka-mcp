import os
import asyncio
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client

async def check():
    transport = (streamable_http_client(sys.argv[1]) if len(sys.argv)>1 else
                 stdio_client(StdioServerParameters(command=sys.executable,args=["server.py"],env={k:v for k,v in os.environ.items() if k.upper().endswith("_PROXY") or k in ("SSL_CERT_FILE","SSL_CERT_DIR")})))
    async with transport as streams:
        async with ClientSession(*streams[:2]) as client:
            await client.initialize()
            assert {"search_by_director","get_latest","get_categories","search","tracker_search_link"} <= {x.name for x in (await client.list_tools()).tools}
            for name,args in [("tracker_search_link",{"query":"Кобзар","sort":"title","days":30}),("get_latest",{}),("get_categories",{}),("search",{"query":"україн"})]:
                result = await client.call_tool(name,args)
                assert not result.isError, result
                print(name,"OK")
asyncio.run(check())
