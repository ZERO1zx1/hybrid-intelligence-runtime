import asyncio
from argparse import Namespace

import pytest
from pydantic import ValidationError

from worker import Task, run

def call(command):
    return asyncio.run(run(Namespace(command=command, text=[])))

def test_real_protocol_discovery():
    response = call("list")
    assert response["protocol"]
    assert "tools" in response["capabilities"]
    by_name = {tool["name"]: tool for tool in response["tools"]}
    assert "outputSchema" in by_name["qwen_generate"]
    assert "inputSchema" in by_name["qwen_generate"]

def test_invalid_request_is_mcp_error():
    assert call("invalid")["isError"]

@pytest.mark.parametrize("params", [{"text": "a"*5001}, {"text":""}, {"text":"ok","max_tokens":257}])
def test_bounded_inputs(params):
    with pytest.raises(ValidationError):
        Task(**params)
