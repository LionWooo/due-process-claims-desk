"""Minimal Meko client.

Talks to a Meko server over its MCP endpoint with nothing but the standard
library. Two reasons to keep it this small:

* the judge can read every line of how the app uses Meko, and
* the app runs the same way on a laptop with no key and no network.

Meko is the context layer: datapacks, memory, knowledge base, conversations
(with reasoning and plan, which is what Meko keeps as a decision trace),
artifacts, and the metrics it already computes.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any


class MekoError(RuntimeError):
    pass


def _find_token() -> str:
    tok = os.environ.get("MEKO_TOKEN")
    if tok:
        return tok.strip()
    try:
        out = subprocess.run(["meko", "token"], capture_output=True, text=True, timeout=20)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip().splitlines()[-1].strip()
    except (OSError, subprocess.SubprocessError):
        pass
    for path in (os.path.expanduser("~/.meko/token"), os.path.expanduser("~/.meko/secrets/token")):
        try:
            with open(path) as fh:
                return fh.read().strip()
        except OSError:
            continue
    raise MekoError("no Meko token: set MEKO_TOKEN or install Meko (https://mekodata.ai/install.sh)")


@dataclass
class Meko:
    """One datapack per run, one MCP call per tool."""

    base: str = os.environ.get("MEKO_URL", "http://127.0.0.1:7777")
    token: str = field(default_factory=_find_token)
    datapack_id: str | None = None
    calls: list[dict[str, Any]] = field(default_factory=list)
    _id: int = 0

    # -- transport -------------------------------------------------------
    def _rpc(self, method: str, params: dict | None = None, retries: int = 4) -> dict:
        self._id += 1
        body = json.dumps({"jsonrpc": "2.0", "id": self._id, "method": method,
                           "params": params or {}}).encode()
        last: Exception | None = None
        for attempt in range(retries):
            req = urllib.request.Request(
                self.base + "/mcp", data=body,
                headers={"Authorization": "Bearer " + self.token,
                         "Content-Type": "application/json",
                         "Accept": "application/json, text/event-stream",
                         "User-Agent": "due-process/1.0"})
            try:
                raw = urllib.request.urlopen(req, timeout=180).read().decode()
                if raw.lstrip().startswith("event:") or "\ndata:" in raw:
                    for line in raw.splitlines():
                        if line.startswith("data:"):
                            raw = line[5:].strip()
                            break
                return json.loads(raw)
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                last = exc
                time.sleep(0.6 * (attempt + 1))
        raise MekoError(f"{method} failed: {last}")

    def tool(self, tool_name: str, **arguments) -> Any:
        if self.datapack_id and "datapack_id" not in arguments:
            arguments["datapack_id"] = self.datapack_id
        reply = self._rpc("tools/call", {"name": tool_name, "arguments": arguments})
        result = reply.get("result", {})
        text = "".join(part.get("text", "") for part in result.get("content", [])
                       if part.get("type") == "text")
        try:
            value = json.loads(text) if text else {}
        except json.JSONDecodeError:
            value = {"raw": text}
        if result.get("isError") or (isinstance(value, dict) and value.get("error")):
            raise MekoError(f"{tool_name}: {value}")
        self.calls.append({"tool": tool_name, "args": {k: v for k, v in arguments.items()
                                                 if k not in ("datapack_id", "conversation_id")}})
        return value

    def initialize(self) -> dict:
        return self._rpc("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                                        "clientInfo": {"name": "due-process", "version": "1.0"}})

    def tools(self) -> list[dict]:
        return self._rpc("tools/list")["result"]["tools"]

    # -- datapacks -------------------------------------------------------
    def new_datapack(self, name: str, description: str, conversation_id: str) -> str:
        dp = self.tool("datapack_create", name=name, description=description,
                       conversation_id=conversation_id)
        self.datapack_id = dp.get("datapack_id") or dp.get("id")
        return self.datapack_id

    def metrics(self, conversation_id: str | None = None) -> dict:
        kwargs = {"conversation_id": conversation_id} if conversation_id else {}
        return self.tool("datapack_metrics", **kwargs)

    def describe(self, conversation_id: str | None = None) -> dict:
        kwargs = {"conversation_id": conversation_id} if conversation_id else {}
        return self.tool("datapack_describe", **kwargs)

    # -- conversations & traces -----------------------------------------
    def conversation(self, title: str, agent_id: str, session_id: str,
                     metadata: dict | None = None) -> str:
        conv = self.tool("conversation_create", title=title, agent_id=agent_id,
                         session_id=session_id, metadata=metadata or {})
        return conv["id"]

    def turn(self, conversation_id: str, agent_id: str, *, input_text: str, output: str,
             reasoning: str, plan: list[str], metadata: dict | None = None,
             seed: str | None = None) -> dict:
        return self.tool("conversation_add_message", conversation_id=conversation_id,
                         agent_id=agent_id, input=input_text, output=output,
                         reasoning=reasoning, plan=plan, metadata=metadata or {},
                         seed=seed)

    def conversation_trace(self, conversation_id: str, agent_id: str, limit: int = 200) -> dict:
        return self.tool("conversation_get", conversation_id=conversation_id, agent_id=agent_id,
                         include_messages=True, limit=limit)

    # -- memory ----------------------------------------------------------
    def remember(self, conversation_id: str, agent_id: str, text: str,
                 metadata: dict | None = None) -> dict:
        return self.tool("memory_add", conversation_id=conversation_id, agent_id=agent_id,
                         text=text, metadata=metadata or {})

    def recall(self, conversation_id: str, query: str, limit: int = 8) -> dict:
        return self.tool("memory_search", conversation_id=conversation_id, query=query,
                         limit=limit)

    def search(self, conversation_id: str, query: str, limit: int = 6,
               force_source: str = "auto") -> dict:
        return self.tool("context_search", conversation_id=conversation_id, query=query,
                         limit=limit, force_source=force_source)

    def promote(self, conversation_id: str, memory_ids: list[str]) -> dict:
        return self.tool("memory_promote", conversation_id=conversation_id,
                         memory_ids=memory_ids)

    def memories(self, conversation_id: str, promoted: bool = False) -> dict:
        return self.tool("memory_get_all", conversation_id=conversation_id, promoted=promoted)

    # -- knowledge base --------------------------------------------------
    def upload(self, conversation_id: str, path: str) -> dict:
        return self.tool("knowledgebase_upload_file", conversation_id=conversation_id,
                         path=os.path.abspath(path))

    def document_status(self, conversation_id: str, document_key: str) -> dict:
        return self.tool("knowledgebase_document_status", conversation_id=conversation_id,
                         document_key=document_key)

    def kb_search(self, conversation_id: str, query: str, limit: int = 5) -> dict:
        return self.tool("knowledgebase_search", conversation_id=conversation_id,
                         query=query, limit=limit)

    # -- artifacts -------------------------------------------------------
    def artifact(self, conversation_id: str, filename: str, content: str,
                 content_type: str = "text/markdown") -> dict:
        import base64
        return self.tool("artifact_put", conversation_id=conversation_id, filename=filename,
                         content_base64=base64.b64encode(content.encode()).decode(),
                         content_type=content_type)

    def artifact_read(self, conversation_id: str, content_hash: str) -> dict:
        return self.tool("artifact_get", conversation_id=conversation_id,
                         content_hash=content_hash)
