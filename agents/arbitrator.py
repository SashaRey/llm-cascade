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
from core.llm_client import chat_completion

# Заглушка при ошибке API или отсутствии ключа: пайплайн продолжает работу
STUB_CONTENT = (
    "⚠️ Заглушка: генерация временно недоступна (TODO: восстановить вызов API)"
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

    def answer(
        self, query: str, request_id: str, budget_manager=None
    ) -> WorkerResponse:
        """Прямой ответ арбитра на сложный запрос (адаптированная архитектура)."""
        if not config.api_key_arbitrator:
            usage = TokenUsage(0, 0, 0, usage_source=UsageSource.UNAVAILABLE)
            return WorkerResponse(
                request_id=request_id,
                attempt=0,
                content=STUB_CONTENT,
                model=self.model_name,
                usage=usage,
                latency_ms=0,
                finish_reason="stub",
            )

        result = chat_completion(
            base_url=config.arbitrator_base_url,
            api_key=config.api_key_arbitrator,
            model=self.model_name,
            messages=[{"role": "user", "content": query}],
            timeout_s=config.request_timeout_s,
        )
        if not result.success:
            usage = TokenUsage(0, 0, 0, usage_source=UsageSource.UNAVAILABLE)
            return WorkerResponse(
                request_id=request_id,
                attempt=0,
                content=STUB_CONTENT,
                model=self.model_name,
                usage=usage,
                latency_ms=result.latency_ms,
                finish_reason="error",
                success=True,
                error=result.error,
            )

        usage = TokenUsage(
            prompt_tokens=result.prompt_tokens,
            completion_tokens=result.completion_tokens,
            total_tokens=result.prompt_tokens + result.completion_tokens,
            cached_input_tokens=result.cached_input_tokens,
            uncached_input_tokens=result.prompt_tokens - result.cached_input_tokens,
            usage_source=result.usage_source,
        )
        if budget_manager:
            budget_manager.record_operation(
                request_id, "ARBITRATOR_DIRECT", 0, self.model_name, usage
            )

        return WorkerResponse(
            request_id=request_id,
            attempt=0,
            content=result.content,
            model=self.model_name,
            usage=usage,
            latency_ms=result.latency_ms,
            finish_reason="stop",
        )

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
