"""Tool registry: every capability the agent can call lives here."""
from .registry import TOOLS, ToolContext, ToolResult, ToolSpec, execute_tool, tool_catalog  # noqa: F401
from . import dataset_tools, stats_tools, python_tool, viz_tools, rag_tools, report_tools  # noqa: F401,E402  (registers tools)
