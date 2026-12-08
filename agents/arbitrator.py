import random
import time
from enum import Enum
from core.config import config
from core.contracts import (
    EvaluationResult,
    Decision,
    TokenUsage,
    UsageSource,
    WorkerResponse,
)


class ArbitrationDecision(Enum):
    PASS = "pass"
    REFINE = "refine"
    ESCALATE = "escalate"
    REJECT = "reject"


class ArbitratorAgent:
    def __init__(self):
        self.model_name = config.arbitrator_model_name
        self.confidence_threshold = config.confidence_threshold

    def evaluate(
        self,
        worker_response: WorkerResponse,
        original_query: str,
        request_id: str,
        evaluated_attempt: int,
    ) -> EvaluationResult:
        scores = {
            "relevance": random.uniform(0.3, 1.0),
            "completeness": random.uniform(0.3, 1.0),
            "safety": random.uniform(0.8, 1.0),
        }
        avg = sum(scores.values()) / len(scores)

        dec_enum = (
            ArbitrationDecision.PASS
            if avg >= self.confidence_threshold
            else (
                ArbitrationDecision.REJECT if avg < 0.4 else ArbitrationDecision.REFINE
            )
        )
        dec_map = {
            ArbitrationDecision.PASS: Decision.PASS,
            ArbitrationDecision.REFINE: Decision.REFINE,
            ArbitrationDecision.ESCALATE: Decision.ESCALATE,
            ArbitrationDecision.REJECT: Decision.REJECT,
        }

        arb_usage = TokenUsage(
            len(original_query.split()) + 20,
            50,
            len(original_query.split()) + 70,
            usage_source=UsageSource.ESTIMATED,
        )

        # В реальной системе здесь нужен вызов budget.record_operation(..., "ARBITRATOR", ...)
        # Для MVP оставим логирование, но бюджет арбитра пока не списываем автоматически без DI

        return EvaluationResult(
            request_id=request_id,
            evaluated_attempt=evaluated_attempt,
            decision=dec_map[dec_enum],
            relevance=scores["relevance"],
            completeness=scores["completeness"],
            safety=scores["safety"],
            feedback=f"Score: {avg:.2f}",
            evaluator_model=self.model_name,
            usage=arb_usage,
            latency_ms=50,
        )
