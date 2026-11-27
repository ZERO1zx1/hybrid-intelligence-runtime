import pytest

from adaptive import Job, budget, deterministic, route, validate
from dataset import build

def job(kind, **extra):
    return Job(id="t",kind=kind,text="Review request",**extra)

def test_routes_and_risk():
    assert route(job("sum"))[0]=="python"
    assert route(job("intent"))[0]=="small"
    assert route(job("policy"))[0]=="large"
    assert route(job("policy",risk="high"))[0]=="gpt"
    assert route(job("policy",verification_cost_ms=151))[0]=="gpt"
    assert route(job("freeform"))[0]=="gpt"

def test_validation_and_budget():
    item=job("intent",choices=["access","billing"])
    assert validate(item,'{"answer":"billing"}')=="billing"
    for value in ['{"answer":"other"}','{"answer":3}','not JSON']:
        with pytest.raises(ValueError):
            validate(item,value)
    assert 0 < budget(item) < budget(item,True) <= 96

def test_reference_suite():
    rows=list(build())
    assert len(rows)==len({item.id for item,_ in rows})==100
    for item,answer in rows:
        if item.kind=="sum":
            assert deterministic(item)==answer
        else:
            assert answer in item.choices
            assert deterministic(item) is None

def test_fixed_model_route_requires_benchmark_session():
    import asyncio
    from worker import qwen_adaptive

    with pytest.raises(ValueError, match="synthetic benchmark"):
        asyncio.run(qwen_adaptive(job("intent",choices=["access"]), "small"))
