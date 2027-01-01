"""A stand-in for a model, in OpenAI's chat format and in that of its Responses API, which
Codex speaks, with fixed answers: model.py PORT LOG

A prompt names a step. The answer to it is one call of the tool that the step needs, and
once the tool has answered, a closing sentence. Every request is written down in LOG.
"""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SHELLS = ("run_shell_command", "shell", "bash", "exec", "terminal", "execute_command", "run_commands", "shell_command", "exec_command")
STEPS = {
    "STEP-FIND": (("moult_search",), {"query": "kettle"}),
    "STEP-RUN": (SHELLS, {"command": "sluice list"}),
    "STEP-GUARDED": (SHELLS, {"command": "sluice flash"}),
}


def text_of(message):
    content = message.get("content") or ""
    return content if isinstance(content, str) else json.dumps(content)


def filled(tool, given):
    """The arguments, with something for whatever else the tool requires."""
    schema, out = tool.get("parameters") or {}, dict(given)
    if "command" in out and "commands" in schema.get("properties", {}):  # Cline takes several
        out = {"commands": [out["command"]]}
    if "command" in out and "cmd" in schema.get("properties", {}):  # Codex
        out = {"cmd": out["command"]}
    elif "command" in out and schema.get("properties", {}).get("command", {}).get("type") == "array":
        out = {"command": ["sh", "-c", out["command"]]}
    for name in schema.get("required", []):
        kind = schema.get("properties", {}).get(name, {}).get("type")
        out.setdefault(name, {"boolean": False, "integer": 1, "number": 1, "array": [], "object": {}}.get(kind, "a trial"))
    return tool["name"], out


def fetched(tools, answered, given):
    """A tool that isn't handed to the model: each program has its own way to it."""
    if "dispatch_action" in tools and not answered:  # OpenClaw
        return "dispatch_action", {"id": "mcp:moult:moult__moult_search", "args": given}
    if "codemode" in tools and not answered:  # Pi: a script, in the one text that the tool takes
        script = f"await api('moult'); return await tools.mcp__moult__moult_search({json.dumps(given)})"
        return "codemode", {next(iter(tools["codemode"]["parameters"]["properties"])): script}
    if "run_typescript" in tools and not answered:  # Mistral Vibe: a script
        return "run_typescript", {"code": f"async function main() {{ return await tools.mcp_moult.moult_search({json.dumps(given)}); }}"}
    if "tool_search" in tools and "tool_call" in tools:  # Qwen Code: search, then call
        if not answered:
            return filled(tools["tool_search"], {"query": "select:mcp__moult__moult_search"})
        if answered == 1:
            names = list(tools["tool_call"]["parameters"]["properties"])
            return "tool_call", {names[0]: "mcp__moult__moult_search", names[1]: given}
    return None


def call_for(body):
    """The tool's name and arguments, or None once it has answered."""
    asked = None
    for at, message in enumerate(body.get("messages", [])):
        for step in STEPS:
            if message.get("role") == "user" and step in text_of(message):
                asked = (step, at)
    if not asked or not body.get("tools"):
        return None
    step, at = asked
    answered = sum(message.get("role") == "tool" for message in body["messages"][at:])
    ends, given = STEPS[step]
    tools = {tool["function"]["name"]: tool["function"] for tool in body["tools"] if "function" in tool}
    if answered and "submit_and_exit" in tools:  # Cline asks on and on until it is called
        return filled(tools["submit_and_exit"], {"summary": "The trial is over."})
    for end in ends:
        for name, tool in tools.items():
            if name.lower() == end or name.endswith(("_" + end, "-" + end, "." + end, "/" + end)):
                return None if answered else filled(tool, given)
    return fetched(tools, answered, given) if step == "STEP-FIND" else None


def as_chat(body):
    """A request of the Responses API as one of the chat format. A server's tools come as a group
    there; each keeps the group's name, which has to be in the call."""
    tools, messages = [], [{"role": "system", "content": body.get("instructions") or ""}]
    for tool in body.get("tools") or []:
        for one in tool.get("tools", []) if tool.get("type") == "namespace" else [tool]:
            group = {"group": tool["name"], "group_says": tool.get("description")} if one is not tool else {}
            tools.append({"type": "function", "function": {**one, "name": "__".join([*([tool["name"]] if group else []), one.get("name") or one.get("type", "")]).replace("____", "__"), "its": one.get("name"), **group}})
    for item in body.get("input") or []:
        kind = item.get("type", "message")
        if kind == "message":
            messages.append({"role": item.get("role"), "content": item.get("content")})
        elif kind.endswith("_output"):
            messages.append({"role": "tool", "content": item.get("output") or item.get("tools")})
        else:
            messages.append({"role": "assistant", "content": None, "tool_calls": [item]})
    return {**{name: value for name, value in body.items() if name not in ("input", "instructions")}, "tools": tools, "messages": messages}


class Answers(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send(self, kind, text, status=200):
        data = text.encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def parts(self, body, call):
        item = {"type": "message", "id": "msg_1", "role": "assistant", "content": [{"type": "output_text", "text": "The trial is over.", "annotations": []}]}
        if call:
            tool = next(tool["function"] for tool in body["tools"] if tool["function"]["name"] == call[0])
            at = len(body["messages"])
            item = {"type": "function_call", "id": f"fc_{at}", "call_id": f"call_{at}", "name": tool["its"], "arguments": json.dumps(call[1]), **({"namespace": tool["group"]} if "group" in tool else {})}
        answer = {"id": "resp_1", "object": "response", "created_at": 1, "model": "stand-in"}
        used = {"input_tokens": 100, "input_tokens_details": {"cached_tokens": 0}, "output_tokens": 5, "output_tokens_details": {"reasoning_tokens": 0}, "total_tokens": 105}
        return [{"type": "response.created", "response": {**answer, "status": "in_progress", "output": []}},
                {"type": "response.output_item.added", "output_index": 0, "item": item},
                {"type": "response.output_item.done", "output_index": 0, "item": item},
                {"type": "response.completed", "response": {**answer, "status": "completed", "output": [item], "usage": used}}]

    def do_GET(self):
        self.send("application/json", json.dumps({"object": "list", "data": [{"id": "stand-in", "object": "model"}]}))

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        responses = self.path.endswith("/responses")
        if responses:
            body = as_chat(body)
        with open(sys.argv[2], "a") as log:
            log.write(json.dumps({"path": self.path, "body": body}) + "\n")
        if not self.path.endswith(("/chat/completions", "/responses")):
            self.send("application/json", '{"error":{"message":"only /chat/completions and /responses here"}}', 404)
            return
        call = call_for(body)
        if responses:
            self.send("text/event-stream", "".join(f"event: {part['type']}\ndata: {json.dumps(part)}\n\n" for part in self.parts(body, call)))
            return
        if call:
            step = {"role": "assistant", "content": None, "tool_calls": [{"index": 0, "id": f"call_{len(body['messages'])}", "type": "function", "function": {"name": call[0], "arguments": json.dumps(call[1])}}]}
            end = "tool_calls"
        else:
            step, end = {"role": "assistant", "content": "The trial is over."}, "stop"
        used = {"prompt_tokens": 100, "completion_tokens": 5, "total_tokens": 105}
        whole = {"id": "chatcmpl-1", "created": 1, "model": "stand-in"}
        if body.get("stream"):
            parts = [{**whole, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": step, "finish_reason": None}]},
                     {**whole, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {}, "finish_reason": end}], "usage": used}]
            self.send("text/event-stream", "".join(f"data: {json.dumps(part)}\n\n" for part in parts) + "data: [DONE]\n\n")
        else:
            self.send("application/json", json.dumps({**whole, "object": "chat.completion", "choices": [{"index": 0, "message": step, "finish_reason": end}], "usage": used}))


ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Answers).serve_forever()
