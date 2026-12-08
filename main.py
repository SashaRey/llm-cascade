import sys
from agents.arbitrator import ArbitratorAgent, ArbitrationDecision
from agents.router import SmartRouter
from agents.worker import WorkerAgent
from core.budget import BudgetManager
from core.contracts import WorkerResponse, EvaluationResult

MAX_ATTEMPTS = 2
budget = BudgetManager()
router = SmartRouter()
worker = WorkerAgent(budget_manager=budget)
arbitrator = ArbitratorAgent()


def run_cascade(query: str):
    _ = router.route(query)
    response: WorkerResponse = None
    verdict: EvaluationResult = None
    feedback = ""
    request_id = f"req_{abs(hash(query)) % 10000}"

    for attempt in range(MAX_ATTEMPTS):
        response = worker.generate(
            query + feedback, request_id=request_id, attempt=attempt
        )
        if not response.success:
            return {"error": response.error}

        verdict = arbitrator.evaluate(
            response, query, request_id=request_id, evaluated_attempt=attempt
        )
        if verdict.decision.value != "refine":
            break  # Сравнение по value для совместимости
        print(f"🔄 REFINE: {verdict.feedback}")
        feedback = f"\n[УЧТИ: {verdict.feedback}]"

    if verdict and verdict.decision.value == "escalate":
        return {"content": "🔴 ESCALATED to Qwen-Max", "model": "qwen4-max"}

    return {
        "content": response.content,
        "model": response.model,
        "cost_rub": str(budget.get_total_spent()),
    }


if __name__ == "__main__":
    user_query = sys.argv[1] if len(sys.argv) > 1 else "Привет"
    print(run_cascade(user_query))
    print(budget.get_stats())
