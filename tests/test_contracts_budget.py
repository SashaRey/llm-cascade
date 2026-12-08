import pytest
from decimal import Decimal
from core.contracts import (
    TokenUsage,
    UsageSource,
    WorkerResponse,
    EvaluationResult,
    Decision,
)
from core.budget import BudgetManager


def test_token_usage_invariants():
    """Проверка строгих контрактов данных"""
    # 1. Валидный случай
    usage = TokenUsage(
        prompt_tokens=100,
        completion_tokens=50,
        total_tokens=150,
        cached_input_tokens=30,
        uncached_input_tokens=70,
    )
    assert usage.prompt_tokens == 100

    # 2. Негативные токены -> ошибка
    with pytest.raises(ValueError):
        TokenUsage(prompt_tokens=-1, completion_tokens=10, total_tokens=9)

    # 3. Несовпадение breakdown (cached + uncached != prompt) -> ошибка
    with pytest.raises(ValueError):
        TokenUsage(
            prompt_tokens=100,
            completion_tokens=50,
            total_tokens=150,
            cached_input_tokens=50,
            uncached_input_tokens=60,
        )

    # 4. Несовпадение total -> ошибка
    with pytest.raises(ValueError):
        TokenUsage(prompt_tokens=100, completion_tokens=50, total_tokens=200)


def test_decimal_arithmetic_precision():
    """
    Контрольный пример из ТЗ:
    1000 uncached input + 500 output, FX 83.3782.
    DeepSeek off-peak: 0.03752019 RUB
    """
    budget = BudgetManager(fx_rate_usd_rub=83.3782)

    usage = TokenUsage(
        prompt_tokens=1000,
        completion_tokens=500,
        total_tokens=1500,
        cached_input_tokens=0,
        uncached_input_tokens=1000,
        usage_source=UsageSource.PROVIDER,
    )

    cost, is_incomplete = budget._calculate_cost("deepseek-flash", usage)

    # (1000 * 0.15 / 1M) + (500 * 0.60 / 1M) = 0.00045 USD
    # 0.00045 * 83.3782 = 0.03752019 RUB
    expected_cost = Decimal("0.03752019")

    assert cost == expected_cost, f"Expected {expected_cost}, got {cost}"
    assert not is_incomplete


def test_cache_pricing():
    """Проверка, что cached токены считаются по сниженному тарифу"""
    budget = BudgetManager(fx_rate_usd_rub=83.3782)

    usage = TokenUsage(
        prompt_tokens=1000,
        completion_tokens=500,
        total_tokens=1500,
        cached_input_tokens=1000,  # Все из кэша
        uncached_input_tokens=0,
        usage_source=UsageSource.PROVIDER,
    )

    cost, _ = budget._calculate_cost("deepseek-flash", usage)

    # (1000 * 0.003 / 1M) + (500 * 0.60 / 1M) = 0.000303 USD
    # 0.000303 * 83.3782 = 0.0252635946 RUB
    expected_cost = Decimal("0.0252635946")
    assert cost == expected_cost


def test_idempotency():
    """Повторная регистрация той же операции не удваивает расход"""
    budget = BudgetManager()
    usage = TokenUsage(prompt_tokens=100, completion_tokens=100, total_tokens=200)

    t1 = budget.record_operation("req_1", "WORKER_INITIAL", 0, "mock-model", usage)
    balance_after_1 = budget.current_balance

    # Повторный вызов с теми же ключами
    t2 = budget.record_operation("req_1", "WORKER_INITIAL", 0, "mock-model", usage)
    balance_after_2 = budget.current_balance

    assert t1 == t2
    assert balance_after_1 == balance_after_2
    assert len(budget.transactions) == 1  # Транзакция только одна


def test_cascade_accounting():
    """
    Сценарий каскада: 5 операций.
    Проверка суммы и отсутствия потерь точности.
    """
    budget = BudgetManager(monthly_limit_rub=1000.0)

    ops = [
        ("req_1", "WORKER_INITIAL", 0, "deepseek-flash", 100, 100),
        ("req_1", "ARBITRATOR", 0, "qwen4-max", 200, 50),
        ("req_1", "WORKER_REFINE", 1, "deepseek-flash", 150, 120),
        ("req_1", "ARBITRATOR", 1, "qwen4-max", 250, 60),
        ("req_1", "STRONG_ESCALATION", 0, "qwen4-max", 300, 200),
    ]

    total_expected = Decimal("0")

    for req_id, op_id, attempt, model, p_tok, c_tok in ops:
        usage = TokenUsage(
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            total_tokens=p_tok + c_tok,
            cached_input_tokens=0,
            uncached_input_tokens=p_tok,
        )
        budget.record_operation(req_id, op_id, attempt, model, usage)

        # Ручной расчет для сверки
        cost, _ = budget._calculate_cost(model, usage)
        total_expected += cost

    stats = budget.get_stats()
    assert len(budget.transactions) == 5
    # Сравниваем с округлением до 4 знаков, как в get_stats
    assert Decimal(stats["total_spent_rub"]) == total_expected.quantize(
        Decimal("0.0001")
    )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
