import time
import random
from core.config import config
from core.budget import BudgetManager

class WorkerAgent:
    """
    Имитация дешевой модели (DeepSeek-V4).
    Работает быстро, но может давать менее точные ответы на сложные темы.
    """
    
    def __init__(self, budget_manager: BudgetManager):
        self.model_name = config.worker_model_name
        self.budget = budget_manager
        
        # Шаблоны ответов для эмуляции (в реальности здесь был бы API call)
        self.responses = [
            "Это базовый ответ от рабочей модели. Для более глубокого анализа рекомендую обратиться к арбитру.",
            "Я обработал ваш запрос. Вот краткая информация по теме...",
            "Готово! Задача выполнена в рамках стандартного тарифа."
        ]

    def generate(self, query: str) -> dict:
        """
        Генерирует ответ и списывает средства.
        Возвращает словарь с результатом и метаданными.
        """
        # 1. Эмуляция задержки (0.2 - 0.5 сек)
        latency = round(random.uniform(0.2, 0.5), 2)
        time.sleep(latency)
        
        # 2. Эмуляция токенов (простой запрос ~50 input / ~80 output)
        prompt_tokens = len(query.split()) + 10
        completion_tokens = random.randint(60, 100)
        
        # 3. Списание средств через BudgetManager
        transaction = self.budget.deduct(
            model_name=self.model_name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens
        )
        
        if not transaction:
            return {
                "success": False,
                "error": "Бюджет исчерпан",
                "model": self.model_name
            }
            
        # 4. Формирование ответа
        return {
            "success": True,
            "model": self.model_name,
            "content": random.choice(self.responses),
            "latency_sec": latency,
            "cost_rub": transaction.cost_rub,
            "tokens": {"prompt": prompt_tokens, "completion": completion_tokens}
        }