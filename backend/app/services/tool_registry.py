import json
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.secrets import SecretCipher
from app.models import McpServer, McpTool, ToolInvocation
from app.services.agent_registry import AgentSnapshot, ToolSnapshot
from app.services.mcp_gateway import McpConnection, McpGateway
from app.services.model import ToolCall
from app.services.retrieval import citation_to_dict, retrieve_chunks


@dataclass(frozen=True)
class ToolConfirmationRequired(Exception):
    confirmation_id: uuid.UUID
    tool_name: str
    arguments_summary: dict[str, Any]
    expires_at: str


def _arguments_summary(arguments: dict[str, Any]) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for key, value in arguments.items():
        if any(
            marker in key.lower()
            for marker in ("token", "password", "secret", "key")
        ):
            summary[key] = "***"
        elif isinstance(value, (str, int, float, bool)) or value is None:
            summary[key] = str(value)[:200] if isinstance(value, str) else value
        else:
            summary[key] = "<structured>"
    return summary


class ToolRegistry:
    def __init__(
        self,
        *,
        session: AsyncSession,
        redis,
        cipher: SecretCipher,
        mcp_gateway: McpGateway,
    ) -> None:
        self.session = session
        self.redis = redis
        self.cipher = cipher
        self.mcp_gateway = mcp_gateway

    async def execute(
        self,
        tool_call: ToolCall,
        *,
        snapshot: AgentSnapshot,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        confirmed: bool = False,
        confirmation_id: uuid.UUID | None = None,
    ) -> str:
        arguments = self._parse_arguments(tool_call.arguments)
        if tool_call.name == "load_skill":
            skill_name = str(arguments.get("name", ""))
            skill = next(
                (
                    item
                    for item in snapshot.skills
                    if item.name == skill_name
                ),
                None,
            )
            if skill is None:
                return "错误：未找到已绑定的技能。"
            invocation = await self._create_invocation(
                conversation_id=conversation_id,
                user_id=user_id,
                snapshot=snapshot,
                tool_name=tool_call.name,
                risk_level="read_only",
                arguments_summary=_arguments_summary(arguments),
            )
            result = skill.instructions
            await self._finish(invocation, result, "completed")
            return result

        tool = next(
            (item for item in snapshot.tools if item.name == tool_call.name),
            None,
        )
        if tool is None:
            return "错误：工具未绑定到当前 Agent。"
        if tool.risk_level == "side_effecting" and not confirmed:
            confirmation = uuid.uuid4()
            invocation = await self._create_invocation(
                conversation_id=conversation_id,
                user_id=user_id,
                snapshot=snapshot,
                tool_name=tool.name,
                risk_level=tool.risk_level,
                arguments_summary=_arguments_summary(arguments),
                confirmation_id=confirmation,
            )
            await self.redis.set(
                f"tool-confirmation:{confirmation}",
                json.dumps(
                    {
                        "conversation_id": str(conversation_id),
                        "user_id": str(user_id),
                        "tool_name": tool.name,
                        "arguments": arguments,
                        "approved": None,
                        "invocation_id": str(invocation.id),
                    },
                    ensure_ascii=False,
                ),
                ex=300,
            )
            raise ToolConfirmationRequired(
                confirmation_id=confirmation,
                tool_name=tool.name,
                arguments_summary=_arguments_summary(arguments),
                expires_at="5 分钟后",
            )

        if confirmation_id is not None:
            invocation = await self.session.scalar(
                select(ToolInvocation).where(
                    ToolInvocation.confirmation_id == confirmation_id
                )
            )
            if invocation is None:
                invocation = await self._create_invocation(
                    conversation_id=conversation_id,
                    user_id=user_id,
                    snapshot=snapshot,
                    tool_name=tool.name,
                    risk_level=tool.risk_level,
                    arguments_summary=_arguments_summary(arguments),
                    confirmation_id=confirmation_id,
                )
            invocation.status = "approved"
            await self.session.commit()
        else:
            invocation = await self._create_invocation(
                conversation_id=conversation_id,
                user_id=user_id,
                snapshot=snapshot,
                tool_name=tool.name,
                risk_level=tool.risk_level,
                arguments_summary=_arguments_summary(arguments),
            )
        try:
            if tool.source == "builtin" and tool.name == "document_search":
                result = await self._document_search(
                    conversation_id,
                    arguments,
                )
            elif tool.source == "mcp":
                result = await self._call_mcp_tool(tool, arguments)
            else:
                raise ValueError("unsupported tool")
            await self._finish(invocation, result, "completed")
            return result
        except Exception as exc:
            invocation.status = "failed"
            invocation.error_message = str(exc)[:500]
            await self.session.commit()
            raise

    async def deny(self, confirmation_id: uuid.UUID) -> None:
        invocation = await self.session.scalar(
            select(ToolInvocation).where(
                ToolInvocation.confirmation_id == confirmation_id
            )
        )
        if invocation is not None and invocation.status == "proposed":
            invocation.status = "denied"
            await self.session.commit()

    @staticmethod
    def _parse_arguments(raw: str) -> dict[str, Any]:
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return {}
        return parsed if isinstance(parsed, dict) else {}

    async def _create_invocation(
        self,
        *,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        snapshot: AgentSnapshot,
        tool_name: str,
        risk_level: str,
        arguments_summary: dict[str, Any],
        confirmation_id: uuid.UUID | None = None,
    ) -> ToolInvocation:
        invocation = ToolInvocation(
            conversation_id=conversation_id,
            user_id=user_id,
            agent_id=snapshot.agent_id,
            confirmation_id=confirmation_id,
            tool_name=tool_name,
            arguments_summary=arguments_summary,
            risk_level=risk_level,
            status="proposed" if confirmation_id else "running",
        )
        self.session.add(invocation)
        await self.session.commit()
        await self.session.refresh(invocation)
        return invocation

    async def _finish(
        self,
        invocation: ToolInvocation,
        result: str,
        status: str,
    ) -> None:
        invocation.status = status
        invocation.result_excerpt = result[:1000]
        await self.session.commit()

    async def _document_search(
        self,
        conversation_id: uuid.UUID,
        arguments: dict[str, Any],
    ) -> str:
        query = str(arguments.get("query", "")).strip()
        if not query:
            return "错误：query 不能为空。"
        try:
            top_k = int(arguments.get("top_k", 4))
        except (TypeError, ValueError):
            top_k = 4
        top_k = min(6, max(1, top_k))
        result = await retrieve_chunks(
            self.session,
            self.redis,
            conversation_id,
            query,
        )
        return json.dumps(
            {
                "citations": [
                    citation_to_dict(item)
                    for item in result.citations[:top_k]
                ],
                "context": result.prompt_block,
            },
            ensure_ascii=False,
        )

    async def _call_mcp_tool(
        self,
        tool: ToolSnapshot,
        arguments: dict[str, Any],
    ) -> str:
        if tool.server_id is None:
            raise ValueError("MCP server binding is missing")
        server = await self.session.get(McpServer, tool.server_id)
        stored_tool = await self.session.scalar(
            select(McpTool).where(
                McpTool.server_id == tool.server_id,
                McpTool.name == tool.name,
            )
        )
        if server is None or stored_tool is None or not stored_tool.is_enabled:
            raise ValueError("MCP tool is unavailable")
        token = (
            self.cipher.decrypt(server.auth_token_ciphertext)
            if server.auth_token_ciphertext
            else None
        )
        response = await self.mcp_gateway.call_tool(
            McpConnection(server.url, token),
            tool.name,
            arguments,
        )
        return json.dumps(response, ensure_ascii=False)
