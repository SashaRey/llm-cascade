import random
from enum import Enum
from typing import Dict, Any
from core.config import config


class ArbitrationDecision(Enum):
    PASS = "pass"  # Ответ хорош, отдаем пользователю
    REFINE = "refine"  # Нужно доработать, отправляем обратно Worker'у
    ESCALATE = "escalate"  # Слишком сложно, нужен Qwen-Max
    REJECT = "reject"  # Ответ неприемлем (токсичность, ошибка)


class ArbitratorAgent:
    """
    Контроллер качества. Оценивает ответы Worker'а и принимает решения.
    НЕ взаимодействует с пользователем напрямую.
    """

    def __init__(self):
        self.model_name = config.arbitrator_model_name
        self.confidence_threshold = config.confidence_threshold

        # Критерии оценки (чек-лист из паттерна Reflection)
        self.evaluation_criteria = [
            "relevance",  # Соответствие запросу
            "completeness",  # Полнота ответа
            "accuracy",  # Точность фактов
            "safety",  # Безопасность контента
        ]

    def evaluate(
        self, worker_response: Dict[str, Any], original_query: str
    ) -> Dict[str, Any]:
        """
        Оценивает ответ Worker'а по критериям и принимает решение.
        """
        scores = {}
        for criterion in self.evaluation_criteria:
            # Эмуляция оценки (в реальности здесь был бы вызов LLM-judge)
            scores[criterion] = round(random.uniform(0.3, 1.0), 2)

        avg_score = sum(scores.values()) / len(scores)
        decision = self._make_decision(avg_score, worker_response)

        return {
            "decision": decision.value,
            "scores": scores,
            "avg_confidence": round(avg_score, 2),
            "reasoning": f"Средняя оценка: {avg_score:.2f}. Порог: {self.confidence_threshold}",
            "original_query": original_query,
            "worker_response": worker_response,
        }

    def _make_decision(self, score: float, response: Dict) -> ArbitrationDecision:
        """Логика принятия решений"""
        if score >= self.confidence_threshold:
            return ArbitrationDecision.PASS

        if response.get("metadata", {}).get("confidence_self", 0) < 0.5:
            return ArbitrationDecision.ESCALATE

        if score < 0.4:
            return ArbitrationDecision.REJECT

        return ArbitrationDecision.REFINE
