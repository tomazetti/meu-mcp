"""Run a local MCP protocol test, without a remote connection."""
import asyncio
import sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    root=Path(__file__).resolve().parent
    async with stdio_client(StdioServerParameters(command=str(root/'mcp-stdio'))) as (reader,writer):
        async with ClientSession(reader,writer) as session:
            await session.initialize()
            tools=await session.list_tools()
            expected={'system_status','list_projects','submit_job','job_status','job_logs','cancel_job','list_workspaces','list_files','read_file','write_file','create_directory','submit_native_job','submit_terminal_job','submit_docker_command','submit_development_command','execute_command'}
            assert {t.name for t in tools.tools}==expected
            status=await session.call_tool('system_status',{})
            assert not status.isError,status
            print(status)
            ws=await session.call_tool('list_workspaces',{})
            assert not ws.isError,ws
            demo=await session.call_tool('read_file',{'workspace':'local-demo','path':'demo.txt'})
            assert not demo.isError and 'MCP_LOCAL_FILES_OK' in str(demo),demo
            print('MCP discovery and read-only call: PASS')

if __name__=='__main__': asyncio.run(main())
