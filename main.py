import sys

from agents.arbitrator import ArbitratorAgent
from agents.classifier import ClassifierAgent
from agents.worker import WorkerAgent
from core.budget import BudgetManager
from core.config import config

# Windows cp1251: эмодзи в логах не должны ронять вывод
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

budget = BudgetManager(
    monthly_limit_rub=config.monthly_budget_rub,
    fx_rate_usd_rub=config.fx_rate_usd_rub,
)
classifier = ClassifierAgent(budget_manager=budget)
worker = WorkerAgent(budget_manager=budget)
arbitrator = ArbitratorAgent()


def run_cascade(query: str) -> dict:
    request_id = f"req_{abs(hash(query)) % 10000}"

    routing = classifier.classify(query, request_id)
    print(f"🧭 Маршрут: {routing['tier']} (источник: {routing['source']})")

    if routing["tier"] == "simple":
        response = worker.generate(query, request_id=request_id, attempt=0)
    else:
        response = arbitrator.answer(query, request_id, budget_manager=budget)

    if not response.success:
        return {"error": response.error}

    return {
        "content": response.content,
        "model": response.model,
        "tier": routing["tier"],
        "cost_rub": str(budget.get_total_spent()),
    }


if __name__ == "__main__":
    user_query = sys.argv[1] if len(sys.argv) > 1 else "Привет"
    print(run_cascade(user_query))
    print(budget.get_stats())
