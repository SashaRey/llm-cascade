"""Классификатор сложности: LLM-тир с regex-fallback на случай ошибки API."""

from agents.router import SmartRouter
from core.config import config
from core.contracts import TokenUsage
from core.llm_client import chat_completion

SYSTEM_PROMPT = (
    "Ты классификатор сложности запросов. Ответь ровно одним словом: "
    "simple — если запрос простой (факт, перевод, арифметика в одно действие, "
    "короткий ответ); complex — если требует рассуждений, анализа, кода, "
    "математики, планирования или развёрнутого ответа."
)


class ClassifierAgent:
    def __init__(self, budget_manager=None):
        self.model_name = config.classifier_model_name
        self.budget = budget_manager
        self._regex_router = SmartRouter()

    def classify(self, query: str, request_id: str) -> dict:
        if not config.classifier_api_key:
            print("⚠️ CLASSIFIER_API_KEY не задан → regex-fallback")
            return self._fallback(query)

        result = chat_completion(
            base_url=config.classifier_base_url,
            api_key=config.classifier_api_key,
            model=self.model_name,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": query},
            ],
            timeout_s=config.request_timeout_s,
            max_tokens=8,
        )

        if result.success:
            answer = result.content.strip().lower()
            tier = None
            if "complex" in answer:
                tier = "complex"
            elif "simple" in answer:
                tier = "simple"
            if tier:
                usage = TokenUsage(
                    prompt_tokens=result.prompt_tokens,
                    completion_tokens=result.completion_tokens,
                    total_tokens=result.prompt_tokens + result.completion_tokens,
                    cached_input_tokens=result.cached_input_tokens,
                    uncached_input_tokens=result.prompt_tokens
                    - result.cached_input_tokens,
                    usage_source=result.usage_source,
                )
                if self.budget:
                    self.budget.record_operation(
                        request_id, "CLASSIFIER", 0, self.model_name, usage
                    )
                return {
                    "tier": tier,
                    "source": "llm",
                    "latency_ms": result.latency_ms,
                    "usage": usage,
                    "model": self.model_name,
                }
            print(f"⚠️ Классификатор вернул нераспознанный ответ: {result.content!r}")

        return self._fallback(query, latency_ms=result.latency_ms)

    def _fallback(self, query: str, latency_ms: int = 0) -> dict:
        model = self._regex_router.route(query)
        tier = "simple" if model == config.worker_model_name else "complex"
        print(f"⚖️ Regex-fallback: {tier}")
        return {
            "tier": tier,
            "source": "regex_fallback",
            "latency_ms": latency_ms,
            "usage": None,
            "model": self.model_name,
        }
