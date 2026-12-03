import time
from dataclasses import dataclass, field
from typing import Dict, Optional


@dataclass
class Transaction:
    """Класс для хранения истории транзакций"""

    timestamp: float
    model_name: str
    cost_rub: float
    prompt_tokens: int = 0
    completion_tokens: int = 0


class BudgetManager:
    def __init__(self, mounthly_limit_rub: float = 250.0):
        self.mounthly_limit = mounthly_limit_rub
        self.current_balance = mounthly_limit_rub
        self.transactions: list[Transaction] = []

        self.prices: Dict[str, float] = {
            "deepseek-v4.1-flash": 0.5,
            "qwen-max": 15.0,
            "mock-model": 0,
        }

    def check_budget(self, required_cost: float) -> bool:
        """Проверяет, хватает ли средств на запрос"""
        return self.current_balance >= required_cost

    def deduct(
        self, model_name: str, prompt_tokens: int, completion_tokens: int
    ) -> Optional[Transaction]:
        """Списывает средства и записывает транзакцию"""
        if model_name not in self.prices:
            raise ValueError(f"Unknown model: {model_name}")

        price_per_1k = self.prices[model_name]
        total_tokens = prompt_tokens + completion_tokens
        cost = (total_tokens / 1000) * price_per_1k

        if not self.check_budget(cost):
            print(f"⛔ Бюджет исчерпан! Не хватает {cost - self.current_balance:.2f} ₽")
            return None

        self.current_balance -= cost
        transaction = Transaction(
            timestamp=time.time(),
            model_name=model_name,
            cost_rub=round(cost, 4),
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )
        self.transactions.append(transaction)
        return transaction

    def get_stats(self) -> Dict:
        """Возвращает статистику расходов"""
        total_spent = sum(t.cost_rub for t in self.transactions)
        return {
            "initial_budget": self.monthly_limit,
            "current_balance": round(self.current_balance, 2),
            "total_spent": round(total_spent, 2),
            "transactions_count": len(self.transactions),
        }
