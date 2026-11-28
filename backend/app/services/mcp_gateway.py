import ipaddress
import json
import socket
import uuid
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx


def validate_mcp_url(url: str, *, allow_private: bool) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("MCP URL must use http or https")
    if not allow_private and parsed.scheme != "https":
        raise ValueError("MCP private or insecure targets are disabled")
    hostname = parsed.hostname.lower()
    if hostname == "localhost" or hostname.endswith(".localhost"):
        if not allow_private:
            raise ValueError("MCP private targets are disabled")
        return
    try:
        addresses = {
            item[4][0]
            for item in socket.getaddrinfo(
                hostname,
                parsed.port or (443 if parsed.scheme == "https" else 80),
                type=socket.SOCK_STREAM,
            )
        }
    except socket.gaierror as exc:
        raise ValueError("MCP target could not be resolved") from exc
    for address in addresses:
        ip = ipaddress.ip_address(address)
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ) and not allow_private:
            raise ValueError("MCP private targets are disabled")


@dataclass(frozen=True)
class McpConnection:
    url: str
    auth_token: str | None = None


@dataclass(frozen=True)
class DiscoveredMcpTool:
    name: str
    description: str
    input_schema: dict[str, Any]


class McpGateway:
    def __init__(
        self,
        *,
        allow_private: bool = False,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.allow_private = allow_private
        self.transport = transport

    def _headers(self, connection: McpConnection) -> dict[str, str]:
        headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        }
        if connection.auth_token:
            headers["Authorization"] = f"Bearer {connection.auth_token}"
        return headers

    async def _post(
        self,
        connection: McpConnection,
        payload: dict[str, Any],
        *,
        session_id: str | None = None,
    ) -> tuple[dict[str, Any] | None, str | None]:
        validate_mcp_url(connection.url, allow_private=self.allow_private)
        headers = self._headers(connection)
        if session_id:
            headers["Mcp-Session-Id"] = session_id
        async with httpx.AsyncClient(
            transport=self.transport,
            timeout=httpx.Timeout(30.0, connect=8.0),
            follow_redirects=False,
        ) as client:
            response = await client.post(
                connection.url,
                headers=headers,
                json=payload,
            )
        if response.status_code in {301, 302, 303, 307, 308}:
            location = response.headers.get("location")
            if not location:
                raise httpx.HTTPError("MCP redirect has no target")
            redirect = McpConnection(
                url=urljoin(connection.url, location),
                auth_token=connection.auth_token,
            )
            return await self._post(
                redirect,
                payload,
                session_id=session_id,
            )
        response.raise_for_status()
        if response.status_code == 202 or not response.content:
            return None, response.headers.get("mcp-session-id") or session_id
        return (
            self._parse_body(response),
            response.headers.get("mcp-session-id") or session_id,
        )

    @staticmethod
    def _parse_body(response: httpx.Response) -> dict[str, Any]:
        if "text/event-stream" in response.headers.get("content-type", ""):
            for line in response.text.splitlines():
                if not line.startswith("data:"):
                    continue
                data = line.removeprefix("data:").strip()
                if not data or data == "[DONE]":
                    continue
                parsed = json.loads(data)
                if isinstance(parsed, dict):
                    return parsed
            raise ValueError("MCP returned no JSON-RPC response")
        parsed = response.json()
        if not isinstance(parsed, dict):
            raise ValueError("MCP returned an invalid response")
        return parsed

    async def discover(
        self,
        connection: McpConnection,
    ) -> list[DiscoveredMcpTool]:
        initialize, session_id = await self._post(
            connection,
            {
                "jsonrpc": "2.0",
                "id": str(uuid.uuid4()),
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {
                        "name": "XIAOWEI",
                        "version": "1.0.0",
                    },
                },
            },
        )
        if initialize is None or "error" in initialize:
            raise ValueError("MCP initialize failed")
        await self._post(
            connection,
            {
                "jsonrpc": "2.0",
                "method": "notifications/initialized",
                "params": {},
            },
            session_id=session_id,
        )
        result, _ = await self._post(
            connection,
            {
                "jsonrpc": "2.0",
                "id": str(uuid.uuid4()),
                "method": "tools/list",
                "params": {},
            },
            session_id=session_id,
        )
        if result is None or "error" in result:
            raise ValueError("MCP tool discovery failed")
        tools = result.get("result", {}).get("tools", [])
        discovered: list[DiscoveredMcpTool] = []
        for item in tools:
            if not isinstance(item, dict) or not isinstance(item.get("name"), str):
                continue
            schema = item.get("inputSchema")
            discovered.append(
                DiscoveredMcpTool(
                    name=item["name"],
                    description=str(item.get("description", "")),
                    input_schema=schema if isinstance(schema, dict) else {},
                )
            )
        return discovered

    async def call_tool(
        self,
        connection: McpConnection,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> Any:
        initialize, session_id = await self._post(
            connection,
            {
                "jsonrpc": "2.0",
                "id": str(uuid.uuid4()),
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {
                        "name": "XIAOWEI",
                        "version": "1.0.0",
                    },
                },
            },
        )
        if initialize is None:
            raise ValueError("MCP initialize failed")
        await self._post(
            connection,
            {
                "jsonrpc": "2.0",
                "method": "notifications/initialized",
                "params": {},
            },
            session_id=session_id,
        )
        response, _ = await self._post(
            connection,
            {
                "jsonrpc": "2.0",
                "id": str(uuid.uuid4()),
                "method": "tools/call",
                "params": {"name": tool_name, "arguments": arguments},
            },
            session_id=session_id,
        )
        if response is None or "error" in response:
            raise ValueError("MCP tool call failed")
        return response.get("result", {})
