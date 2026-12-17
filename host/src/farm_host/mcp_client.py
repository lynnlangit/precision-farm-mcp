"""The host's MCP client and tool router: launches the six Precision Farm
MCP servers as stdio child processes (never HTTP, never a network call --
this is what "local-first, no network access" actually looks like at the
transport level) and routes tool calls to them. The host application (query
planner, reconciliation, audit) is the only thing that talks to this; no
other layer reaches an MCP server directly.
"""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import json
import os
import time

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from .farms import REPO_ROOT

# The one field name, across every tool response in this system, that carries
# raw farmer-authored free text (the cost ledger's Notes column) rather than
# a value the host or a test relies on for an exact match. See
# host/tests/test_untrusted_completeness.py: every string field on every
# server's response models must be classified into exactly this set or
# DETERMINISTIC_STRING_FIELDS below -- an unclassified new free-text field
# fails that test rather than silently reaching the model unwrapped.
UNTRUSTED_FREE_TEXT_FIELDS = frozenset({"notes"})

DETERMINISTIC_STRING_FIELDS = frozenset(
    {
        "canonical_id",
        "canonical_boundary_name",
        "verdict",
        "code",
        "display_name",
        "method",
        "crop",
        "cost_basis",
        "field_name",
        "line_item",
        "note",
        "data_dir",
        "built_at",
        "mapping_version",
        "product",
        "rate_unit",
        "timestamp",
        "error",
        "run",
        "pending_key",
        "exported_to",
        "unavailable_reason",
        "asked_name",
        "min_field_name",
        "max_field_name",
        "input",
        "unit",
        "as_logged_unit",
        # as-applied.get_herbicide_history: the weeding robot's name and
        # units as its own log writes them (like product and rate_unit), and
        # a code-built "less"/"more"/"the same".
        "robot",
        "robot_used",
        "as_logged_herbicide_unit",
        "as_logged_area_unit",
        # field-registry.records_behind: file paths, tab names and
        # code-built row/ticket/product lists, the same kind of structured
        # value as field_name and product. Never shown to the narrator.
        "kind",
        "label",
        "path",
        "tab",
        "count_text",
        "which",
        # field-registry.field_map: boundary-file field names and the CRS
        # code each season's file declared. Drawn on the map, never narrated.
        "name",
        "source_crs",
    }
)


def _untrusted_paths(data: object, prefix: str = "") -> frozenset[str]:
    """Recursively finds every UNTRUSTED_FREE_TEXT_FIELDS key in a tool
    response, returning dotted/indexed paths into it (e.g. "notes",
    "results[2].notes"). Used to tell narrate_verified's prompt builder which
    strings to delimit as untrusted -- the response dict itself is never
    mutated, so exports and every other consumer see the farmer's own text
    unmodified.
    """
    paths: set[str] = set()
    if isinstance(data, dict):
        for key, value in data.items():
            path = f"{prefix}.{key}" if prefix else key
            if key in UNTRUSTED_FREE_TEXT_FIELDS and isinstance(value, str):
                paths.add(path)
            else:
                paths |= _untrusted_paths(value, path)
    elif isinstance(data, list):
        for i, item in enumerate(data):
            paths |= _untrusted_paths(item, f"{prefix}[{i}]")
    return frozenset(paths)


@dataclasses.dataclass(frozen=True)
class ToolResult:
    data: dict
    untrusted_paths: frozenset[str]

# server logical name -> (directory under servers/, importable module name)
SERVERS: dict[str, tuple[str, str]] = {
    "field-registry": ("mcp-field-registry", "mcp_field_registry"),
    "yield-history": ("mcp-yield-history", "mcp_yield_history"),
    "as-applied": ("mcp-as-applied", "mcp_as_applied"),
    "cost-ledger": ("mcp-cost-ledger", "mcp_cost_ledger"),
    "report-export": ("mcp-report-export", "mcp_report_export"),
    "weather-history": ("mcp-weather-history", "mcp_weather_history"),
}


# Every server child gets these unless env_overrides says otherwise: no
# FastMCP banner, no "Update available" check (a network call) and no INFO
# "Starting MCP server" lines on every question. Warnings and errors still
# show.
DEFAULT_CHILD_ENV: dict[str, str] = {
    "FASTMCP_SHOW_SERVER_BANNER": "false",
    "FASTMCP_CHECK_FOR_UPDATES": "off",
    "FASTMCP_LOG_LEVEL": "WARNING",
}

# How long one server may take to answer `initialize`. The first start of a
# server builds its .venv inside this window, so the default is generous.
START_TIMEOUT_ENV = "FARM_SERVER_START_TIMEOUT"
DEFAULT_START_TIMEOUT_SECONDS = 120.0


def _start_timeout_from_env() -> float:
    raw = os.environ.get(START_TIMEOUT_ENV)
    if not raw:
        return DEFAULT_START_TIMEOUT_SECONDS
    try:
        value = float(raw)
    except ValueError:
        return DEFAULT_START_TIMEOUT_SECONDS
    return value if value > 0 else DEFAULT_START_TIMEOUT_SECONDS


def _params_for(name: str, env: dict[str, str] | None = None) -> StdioServerParameters:
    dir_name, module_name = SERVERS[name]
    server_path = REPO_ROOT / "servers" / dir_name
    return StdioServerParameters(
        command="uv",
        args=["run", "--project", str(server_path), "python", "-m", module_name],
        env={**DEFAULT_CHILD_ENV, **(env or {})},
    )


class ServerStartTimeout(Exception):
    """A server didn't finish starting (answer `initialize`) in time --
    usually its first run, while uv builds its environment."""

    def __init__(self, name: str, timeout: float):
        self.server = name
        self.timeout = timeout
        super().__init__(
            f"Server {name} didn't start within {timeout:g}s -- the first run builds "
            "its environment. Run `uv run --project host farm-preflight` once to build "
            f"every server, or raise {START_TIMEOUT_ENV}."
        )


class ToolCallFailed(Exception):
    """Raised when a tool call comes back as an MCP-protocol-level error
    (isError=True) -- distinct from a structured refusal, which is a normal,
    successfully-returned {"error": ..., "code": ...} payload.
    """


class MCPFleet:
    """Async context manager: launches the requested servers, holds one
    ClientSession per server, and exposes call() as the single choke point
    for every tool invocation the host makes.
    """

    def __init__(
        self,
        server_names: list[str] | None = None,
        env_overrides: dict[str, str] | None = None,
        start_timeout: float | None = None,
    ):
        self.server_names = server_names or list(SERVERS)
        self.start_timeout = start_timeout if start_timeout is not None else _start_timeout_from_env()
        # Seconds each server took to start (launch + initialize), for preflight.
        self.start_seconds: dict[str, float] = {}
        # Passed straight to each spawned server's StdioServerParameters.env --
        # stdio_client merges this on top of a curated safe subset of the
        # parent's own environment (PATH, HOME, ...), it doesn't replace it.
        # Tests use this to point every server's FARM_DATA_DIR/FARM_AUDIT_LOG/
        # FARM_CONFIRM_STORE at isolated tmp paths instead of the real data/.
        self.env_overrides = env_overrides
        self._stack = contextlib.AsyncExitStack()
        self.sessions: dict[str, ClientSession] = {}

    async def __aenter__(self) -> MCPFleet:
        for name in self.server_names:
            started = time.monotonic()
            params = _params_for(name, env=self.env_overrides)
            read, write = await self._stack.enter_async_context(stdio_client(params))
            session = await self._stack.enter_async_context(ClientSession(read, write))
            try:
                await asyncio.wait_for(session.initialize(), timeout=self.start_timeout)
            except TimeoutError:
                await self._stack.aclose()
                raise ServerStartTimeout(name, self.start_timeout) from None
            self.start_seconds[name] = time.monotonic() - started
            self.sessions[name] = session
        return self

    async def __aexit__(self, *exc_info) -> None:
        await self._stack.aclose()

    async def call(self, server: str, tool: str, **kwargs) -> ToolResult:
        session = self.sessions[server]
        result = await session.call_tool(tool, kwargs)
        if result.is_error:
            text = result.content[0].text if result.content else "unknown error"
            raise ToolCallFailed(f"{server}.{tool}: {text}")
        if result.structured_content is not None:
            data = result.structured_content
        elif result.content and hasattr(result.content[0], "text"):
            try:
                data = json.loads(result.content[0].text)
            except json.JSONDecodeError:
                data = {"raw": result.content[0].text}
        else:
            data = {}
        return ToolResult(data=data, untrusted_paths=_untrusted_paths(data))
