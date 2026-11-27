"""Typed routing and verification for bounded, read-only tasks."""
import json
import re
from typing import Literal

from pydantic import BaseModel, Field

class Job(BaseModel):
    id: str
    kind: Literal["sum","intent","policy","approval","freeform"]
    text: str = Field(max_length=10000)
    numbers: list[int] = Field(default_factory=list, max_length=100)
    choices: list[str] = Field(default_factory=list, max_length=8)
    verification_cost_ms: int = Field(default=0, ge=0)
    risk: Literal["routine","high"] = "routine"

class Answer(BaseModel):
    answer: str | int

def route(job):
    if job.risk == "high" or job.kind in ("approval","freeform"):
        return "gpt", "Sensitive or the result has no cheap local verifier"
    if job.kind == "sum":
        return "python", "Typed arithmetic has an exact executor"
    if job.verification_cost_ms > 150:
        return "gpt", "Declared verification estimate exceeds local policy budget"
    if job.kind == "intent" and len(job.text) <= 300:
        return "small", "Short classification with a closed vocabulary"
    return "large", "Multiple rules or longer source text"

def contract(job):
    if job.kind == "sum":
        return f"Add these integers: {job.numbers}."
    return f"{job.text}\nAllowed answers: {', '.join(job.choices)}."

def prompt(job, retry=False):
    source = contract(job)
    # Keep the entire source. Collapse horizontal formatting only in these plain-text contracts.
    compact = "\n".join(re.sub(r"[ \t]+", " ", line).strip() for line in source.splitlines() if line.strip())
    suffix = " Use exactly one of the allowed values." if retry and job.choices else ""
    return compact + suffix

def budget(job, retry=False):
    size = max((len(x) for x in job.choices), default=10)
    return min(96, max(18, size+12) * (2 if retry else 1))

def validate(job, response):
    answer = Answer.model_validate_json(response, strict=True).answer
    if job.kind == "sum":
        if type(answer) is not int or answer != sum(job.numbers):
            raise ValueError("arithmetic check failed")
    elif type(answer) is not str or answer not in job.choices:
        raise ValueError("answer is outside the allowed vocabulary")
    return answer

def deterministic(job):
    return sum(job.numbers) if job.kind == "sum" else None
