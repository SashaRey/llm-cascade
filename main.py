from agents.arbitrator import ArbitratorAgent, ArbitrationDecision
from agents.router import SmartRouter
from agents.worker import WorkerAgent
from core.budget import BudgetManager

router = SmartRouter()
worker = WorkerAgent()
arbitrator = ArbitratorAgent()


def run_cascade(query: str):
    # 1. Роутинг (бесплатно, RegEx)

    target_model = router.route(query)

    # 2. Генерация (платно, если не mock)
    response = worker.generate(query)

    # 3. Проверка качества (платно/бесплатно)

    verdict = arbitrator.evaluate(response, query)

    # 4. Логика цикла (БЕСПЛАТНО, чистый Python)
    if verdict.decision == ArbitrationDecision.REFINE:
        # Повторяем шаг 2, но уже бесплатно (mock) или с лимитом попыток
        return run_cascade_with_feedback(query, verdict.reasoning)

    elif verdict.decision == "ESCALATE":
        # Только здесь тратим дорогой Qwen-Max
        return qwen_max.generate(query)

    return response


def run_cascade_with_feedback(query: str, feedback: str):
    """Заглушка для доработки ответа"""
    print(f"🔄 REFINE: {feedback}")
    return worker.generate(query + f"\n[УЧТИ: {feedback}]")


qwen_max_stub = lambda q: {
    "content": "🔴 ESCALATED to Qwen-Max",
    "model": "qwen-max"}