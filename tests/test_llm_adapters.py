"""Run the real provider SDKs against a simulated HTTP server to check request and response handling."""

import json

import anthropic._base_client
import openai._base_client


def _http_lib(base_client_module):
    """The HTTP library an SDK is built on: `httpx2` in newer releases, `httpx` in older ones."""
    return getattr(base_client_module, "httpx2", None) or getattr(base_client_module, "httpx")


_ahttp = _http_lib(anthropic._base_client)
_ohttp = _http_lib(openai._base_client)

from indiainvest.agents.llm import AnthropicLLM, OpenAICompatLLM

TOOLS = [{"name": "quote", "description": "Price", "parameters": {
    "type": "object", "properties": {"symbol": {"type": "string"}}, "required": ["symbol"]}}]


def test_anthropic_round_trip():
    requests = []
    replies = [
        {"id": "m1", "type": "message", "role": "assistant", "model": "claude-x",
         "content": [{"type": "text", "text": "Checking."},
                     {"type": "tool_use", "id": "tu_1", "name": "quote", "input": {"symbol": "TCS"}}],
         "stop_reason": "tool_use", "stop_sequence": None,
         "usage": {"input_tokens": 10, "output_tokens": 5}},
        {"id": "m2", "type": "message", "role": "assistant", "model": "claude-x",
         "content": [{"type": "text", "text": "TCS is ₹1,500 [1]."}],
         "stop_reason": "end_turn", "stop_sequence": None,
         "usage": {"input_tokens": 20, "output_tokens": 7}},
    ]

    def handler(request):
        requests.append(json.loads(request.content))
        return _ahttp.Response(200, json=replies[len(requests) - 1])

    llm = AnthropicLLM("claude-x", "sk-test")
    llm.client = llm.client.with_options(http_client=_ahttp.Client(transport=_ahttp.MockTransport(handler)))
    conv = llm.conversation("SYSTEM", TOOLS, "Price of TCS?")
    t1 = conv.send()
    assert t1.tool_calls[0].name == "quote" and t1.tool_calls[0].args == {"symbol": "TCS"}
    assert t1.input_tokens == 10
    conv.add_tool_results([("tu_1", '{"data": 1500}')])
    t2 = conv.send()
    assert t2.text == "TCS is ₹1,500 [1]." and not t2.tool_calls

    first, second = requests
    assert first["system"] == "SYSTEM" and first["tools"][0]["input_schema"]["required"] == ["symbol"]
    assert [m["role"] for m in second["messages"]] == ["user", "assistant", "user"]
    assert second["messages"][1]["content"][1]["type"] == "tool_use"
    assert second["messages"][2]["content"][0] == {"type": "tool_result", "tool_use_id": "tu_1",
                                                   "content": '{"data": 1500}'}


def _openai_reply(message, n):
    return {"id": f"c{n}", "object": "chat.completion", "created": 0, "model": "m",
            "choices": [{"index": 0, "message": message, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 11, "completion_tokens": 3, "total_tokens": 14}}


def _run_openai(name, base_url):
    requests = []
    replies = [
        _openai_reply({"role": "assistant", "content": None, "tool_calls": [
            {"id": "call_1", "type": "function",
             "function": {"name": "quote", "arguments": '{"symbol": "INFY"}'}}]}, 1),
        _openai_reply({"role": "assistant", "content": "Done [1]."}, 2),
    ]

    def handler(request):
        requests.append((str(request.url), json.loads(request.content)))
        return _ohttp.Response(200, json=replies[len(requests) - 1])

    llm = OpenAICompatLLM(name, "m", "key", base_url)
    llm.client = llm.client.with_options(http_client=_ohttp.Client(transport=_ohttp.MockTransport(handler)))
    conv = llm.conversation("SYS", TOOLS, "Price of INFY?")
    t1 = conv.send()
    assert t1.tool_calls[0].args == {"symbol": "INFY"} and t1.input_tokens == 11
    conv.add_tool_results([("call_1", '{"data": 1}')])
    assert conv.send().text == "Done [1]."
    return requests


def test_openai_round_trip():
    reqs = _run_openai("openai", None)
    url, body = reqs[1]
    assert url.startswith("https://api.openai.com/v1/chat/completions")
    assert "max_completion_tokens" in body and "max_tokens" not in body
    assert [m["role"] for m in body["messages"]] == ["system", "user", "assistant", "tool"]
    assert body["messages"][3] == {"role": "tool", "tool_call_id": "call_1", "content": '{"data": 1}'}
    assert body["tools"][0]["function"]["name"] == "quote"


def test_gemini_uses_compatible_endpoint():
    reqs = _run_openai("google", "https://generativelanguage.googleapis.com/v1beta/openai/")
    url, body = reqs[0]
    assert url.startswith("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions")
    assert "max_tokens" in body
