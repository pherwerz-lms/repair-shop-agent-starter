"""An MCP client for the loop: list a server's tools, and send it the calls.

The SDK is asynchronous and the loop is not. A "portal" from anyio runs the
client in a second thread, and portal.call() waits for its answer.
"""

import os
import sys
from contextlib import contextmanager
from pathlib import Path

from anyio.from_thread import start_blocking_portal
from mcp import Client, StdioServerParameters


class McpTools:
    def __init__(self, portal, client):
        self.portal = portal
        self.client = client
        listed = portal.call(client.list_tools).tools
        self.definitions = [model_tool(tool) for tool in listed]

    def call(self, name, arguments):
        result = self.portal.call(self.client.call_tool, name, arguments)
        text = "\n".join(block.text for block in result.content if block.type == "text")
        return text, bool(result.is_error)


def model_tool(tool):
    """One MCP tool, in the shape that the model API takes."""
    return {"name": tool.name, "description": tool.description or "", "input_schema": tool.input_schema}


def server_command(path):
    """How to start a server file with the Python that is running now."""
    path = Path(path).resolve()
    env = {"SHOP_DATA": os.environ["SHOP_DATA"]} if "SHOP_DATA" in os.environ else {}
    return StdioServerParameters(command=sys.executable, args=[str(path)], cwd=path.parent, env=env)


@contextmanager
def connect(target):
    """with connect(server_command("servers/shop_server.py")) as tools: ..."""
    with start_blocking_portal() as portal:
        with portal.wrap_async_context_manager(Client(target)) as client:
            yield McpTools(portal, client)
