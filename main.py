import sys

from agents.arbitrator import ArbitratorAgent, ArbitrationDecision
from agents.router import SmartRouter
from agents.worker import WorkerAgent
from core.budget import BudgetManager

# Максимальное число попыток генерации (первичная + одна доработка)
MAX_ATTEMPTS = 2

budget = BudgetManager()
router = SmartRouter()
worker = WorkerAgent(budget_manager=budget)
arbitrator = ArbitratorAgent()


def run_cascade(query: str):
    # 1. Роутинг (бесплатно, RegEx)
    _ = router.route(query)

    response = None
    verdict = None
    feedback = ""

    # 2. Генерация (платно, если не mock) и 3. Проверка качества (платно/бесплатно),
    # не более MAX_ATTEMPTS попыток
    for attempt in range(MAX_ATTEMPTS):
        response = worker.generate(query + feedback)
        verdict = arbitrator.evaluate(response, query)

        if verdict["decision"] != ArbitrationDecision.REFINE.value:
            break

        print(f"🔄 REFINE: {verdict['reasoning']}")
        feedback = f"\n[УЧТИ: {verdict['reasoning']}]"

    # 4. Логика цикла (БЕСПЛАТНО, чистый Python)
    if verdict["decision"] == ArbitrationDecision.ESCALATE.value:
        # Только здесь тратим дорогой Qwen-Max
        return qwen_max_stub(query)

    return response


qwen_max_stub = lambda q: {
    "content": "🔴 ESCALATED to Qwen-Max",
    "model": "qwen-max"}


if __name__ == "__main__":
    user_query = sys.argv[1] if len(sys.argv) > 1 else "Привет"

    result = run_cascade(user_query)
    print(f"✅ Результат: {result}")

    # Итоговый отчёт бюджета
    print("✅ Итоговый отчёт бюджета:")
    for key, value in budget.get_stats().items():
        print(f"  {key}: {value}")
