import asyncio
import os
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def test_connection():
    server_script = os.path.join(os.getcwd(), "src", "mcp_sqlite_server.py")
    server_params = StdioServerParameters(
        command=sys.executable,
        args=[server_script],
        env=os.environ.copy()
    )
    
    print(f"Connecting to MCP server: {server_script}...")
    try:
        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                print("Initializing session...")
                await asyncio.wait_for(session.initialize(), timeout=10)
                print("Session initialized!")
                
                print("Listing tools...")
                tools = await session.list_tools()
                print(f"Found {len(tools.tools)} tools.")
                for tool in tools.tools:
                    print(f" - {tool.name}")
    except asyncio.TimeoutError:
        print("Timeout initializing session.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(test_connection())
