import re
from core.config import config


class SmartRouter:
    """
    Роутер второго уровня.
    Использует рег. выражения для более точного выявления сложных запросов.
    """

    def __init__(self):
        self.worker_model = config.worker_model_name
        self.arbitrator_model = config.arbitrator_model_name

        # Паттерны для сложных задач (игнорируем регистр через re.IGNORECASE)
        self.complex_patterns = [
            r"\b(анализ|сравн|архитектур|оптимиз)\w*",  # Слова: анализ, сравнение, архитектура...
            r"\b(код|функци|класс|дебаг|ошибк|исправ)\w*",  # Слова: код, функция, отладка...
            r"\b(математик|вычисл|формула|интеграл)\w*",  # Слова: математика, вычисления...
            r"\b(план|структур|этап|дорожн.*карт)\w*",  # Слова: план, структура, roadmap...
        ]

        # Компилируем паттерны для скорости работы
        self.compiled_patterns = [
            re.compile(p, re.IGNORECASE | re.UNICODE) for p in self.complex_patterns
        ]

    def route(self, query: str) -> str:
        """
        Принимает запрос и возвращает имя модели.
        """
        # 1. Проверка на длину (оставляем как быстрый фильтр)
        if len(query) > 300:
            return self.arbitrator_model

        # 2. Проверка по регулярным выражениям
        for pattern in self.compiled_patterns:
            if pattern.search(query):
                return self.arbitrator_model

        # 3. Fallback на дешевую модель
        return self.worker_model

    def get_routing_details(self, query: str) -> dict:
        """
        Возвращает детальную информацию о решении роутера.
        """

        model = self.route(query)
        matched_pattern = None

        for p_str, pattern in zip(self.complex_patterns, self.compiled_patterns):

            if pattern.search(query):
                matched_pattern = p_str
                break

        return {
            "selected_model": model,
            "matched_regex": matched_pattern,
            "query_length": len(query),
        }
