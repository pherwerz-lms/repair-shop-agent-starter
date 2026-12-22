"""Where the loop gets its tools. Two kinds, with the same two parts.

    tools.definitions            the list that the model reads
    tools.call(name, arguments)  ->  (text, failed)

LocalTools runs Python functions in this program. McpTools, in
agent/mcp_tools.py, sends the calls to an MCP server.
"""

import json


class LocalTools:
    def __init__(self, definitions, functions, errors):
        self.definitions = definitions
        self.functions = functions
        self.errors = errors  # the kind of exception whose message the model may read

    def call(self, name, arguments):
        if name not in self.functions:
            return f"There is no tool called {name}. The tools are: {', '.join(self.functions)}.", True
        try:
            result = self.functions[name](**arguments)
        except self.errors as problem:
            return str(problem), True
        except TypeError:
            return f"The arguments for {name} do not fit. Check its names and required fields, and call it again.", True
        return json.dumps(result, ensure_ascii=False), False


def shop_tools():
    from shop import tools

    return LocalTools(tools.DEFINITIONS, tools.FUNCTIONS, tools.ShopError)
