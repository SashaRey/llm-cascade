import time
import random
from core.config import config
from core.budget import BudgetManager
from core.contracts import WorkerResponse, TokenUsage, UsageSource


class WorkerAgent:
    def __init__(self, budget_manager: BudgetManager):
        self.model_name = config.worker_model_name
        self.budget = budget_manager
        self.responses = ["Базовый ответ...", "Задача выполнена.", "Нужен рефайн."]

    def generate(self, query: str, request_id: str, attempt: int) -> WorkerResponse:
        latency_ms = int(random.uniform(200, 500))
        time.sleep(latency_ms / 1000.0)

        prompt_tokens = len(query.split()) + 10
        completion_tokens = random.randint(60, 100)
        cached_input = int(prompt_tokens * 0.3)  # Эмуляция кэша

        usage = TokenUsage(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
            cached_input_tokens=cached_input,
            uncached_input_tokens=prompt_tokens - cached_input,
            usage_source=UsageSource.ESTIMATED,
        )

        op_id = "WORKER_INITIAL" if attempt == 0 else "WORKER_REFINE"
        transaction = self.budget.record_operation(
            request_id, op_id, attempt, self.model_name, usage
        )

        if not transaction:
            return WorkerResponse(
                request_id,
                attempt,
                "",
                self.model_name,
                usage,
                latency_ms,
                "error",
                False,
                "Budget fail",
            )

        return WorkerResponse(
            request_id=request_id,
            attempt=attempt,
            content=random.choice(self.responses),
            model=self.model_name,
            usage=usage,
            latency_ms=latency_ms,
            finish_reason="stop",
        )
