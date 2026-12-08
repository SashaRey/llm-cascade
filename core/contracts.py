from dataclasses import dataclass
from enum import Enum
from typing import Optional
from decimal import Decimal


class UsageSource(Enum):
    PROVIDER = "provider"
    ESTIMATED = "estimated"
    UNAVAILABLE = "unavailable"


class Decision(Enum):
    PASS = "pass"
    REFINE = "refine"
    ESCALATE = "escalate"
    REJECT = "reject"


@dataclass
class TokenUsage:
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cached_input_tokens: int = 0
    uncached_input_tokens: int = 0
    reasoning_tokens: Optional[int] = None
    usage_source: UsageSource = UsageSource.ESTIMATED

    def __post_init__(self):
        if self.prompt_tokens < 0 or self.completion_tokens < 0:
            raise ValueError("Token counts must be non-negative")
        if self.cached_input_tokens == 0 and self.uncached_input_tokens == 0:
            self.uncached_input_tokens = self.prompt_tokens
        if self.cached_input_tokens + self.uncached_input_tokens != self.prompt_tokens:
            raise ValueError(f"Cached + Uncached != Prompt")
        if self.total_tokens != self.prompt_tokens + self.completion_tokens:
            raise ValueError(f"Total != Prompt + Completion")


@dataclass
class WorkerResponse:
    request_id: str
    attempt: int
    content: str
    model: str
    usage: TokenUsage
    latency_ms: int
    finish_reason: str
    success: bool = True
    error: Optional[str] = None


@dataclass
class EvaluationResult:
    request_id: str
    evaluated_attempt: int
    decision: Decision
    relevance: float
    completeness: float
    safety: float
    feedback: str
    evaluator_model: str
    usage: TokenUsage
    latency_ms: int
    error: Optional[str] = None

    def __post_init__(self):
        for name, val in [
            ("relevance", self.relevance),
            ("completeness", self.completeness),
            ("safety", self.safety),
        ]:
            if not (0.0 <= val <= 1.0):
                raise ValueError(f"{name} out of range")
