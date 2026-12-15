import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from decimal import Decimal
from core.contracts import TokenUsage, UsageSource


@dataclass
class PriceProfile:
    provider: str
    model_id: str
    region: str
    currency: str
    input_price_per_1m: Decimal
    output_price_per_1m: Decimal
    cached_input_price_per_1m: Optional[Decimal] = None
    pricing_mode: str = "standard"
    source_url: str = ""
    retrieved_at: str = ""


@dataclass
class Transaction:
    timestamp: float
    request_id: str
    operation_id: str
    attempt: int
    model_name: str
    cost_rub: Decimal
    usage: TokenUsage
    fx_rate: Decimal
    price_profile_snapshot: Dict[str, str]
    is_incomplete: bool = False


class BudgetManager:
    def __init__(self, monthly_limit_rub: float = 250.0, fx_rate_usd_rub: float = 92.0):
        self.monthly_limit = Decimal(str(monthly_limit_rub))
        self.current_balance = self.monthly_limit
        self.fx_rate = Decimal(str(fx_rate_usd_rub))
        self.transactions: List[Transaction] = []
        self.processed_operations: set = set()

        # Тарифы (Decimal из строк!)
        self.price_profiles: Dict[str, PriceProfile] = {
            "deepseek-flash": PriceProfile(
                provider="DeepSeek",
                model_id="deepseek-flash",
                region="Global",
                currency="USD",
                input_price_per_1m=Decimal("0.15"),
                cached_input_price_per_1m=Decimal("0.003"),
                output_price_per_1m=Decimal("0.60"),
                pricing_mode="off_peak",
                source_url="https://api-docs.deepseek.com/quick_start/pricing",
                retrieved_at="2026-12-08",
            ),
            "qwen4-max": PriceProfile(
                provider="Alibaba",
                model_id="qwen4-max",
                region="Singapore",
                currency="USD",
                input_price_per_1m=Decimal("1.50"),
                output_price_per_1m=Decimal("4.50"),
                source_url="https://www.alibabacloud.com/help/en/model-studio/model-pricing",
                retrieved_at="2026-12-08",
            ),
            # Рыночные тарифы OpenRouter (декабрь 2026), курс 92 ₽/$
            "deepseek/deepseek-chat": PriceProfile(
                provider="OpenRouter",
                model_id="deepseek/deepseek-chat",
                region="Global",
                currency="USD",
                input_price_per_1m=Decimal("0.0458"),
                output_price_per_1m=Decimal("0.27"),
                source_url="https://openrouter.ai/deepseek/deepseek-chat",
                retrieved_at="2026-12-15",
            ),
            "qwen/qwen-plus": PriceProfile(
                provider="OpenRouter",
                model_id="qwen/qwen-plus",
                region="Global",
                currency="USD",
                input_price_per_1m=Decimal("0.40"),
                output_price_per_1m=Decimal("1.20"),
                source_url="https://openrouter.ai/qwen/qwen-plus",
                retrieved_at="2026-12-15",
            ),
            "qwen/qwen-2.5-coder-32b-instruct": PriceProfile(
                provider="OpenRouter",
                model_id="qwen/qwen-2.5-coder-32b-instruct",
                region="Global",
                currency="USD",
                input_price_per_1m=Decimal("0.08"),
                output_price_per_1m=Decimal("0.08"),
                source_url="https://openrouter.ai/qwen/qwen-2.5-coder-32b-instruct",
                retrieved_at="2026-12-15",
            ),
            "mock-model": PriceProfile(
                provider="Mock",
                model_id="mock-model",
                region="Local",
                currency="RUB",
                input_price_per_1m=Decimal("0"),
                output_price_per_1m=Decimal("0"),
            ),
        }

    def _calculate_cost(
        self, model_name: str, usage: TokenUsage
    ) -> tuple[Decimal, bool]:
        if model_name not in self.price_profiles:
            raise ValueError(f"Unknown model: {model_name}")
        profile = self.price_profiles[model_name]
        is_incomplete = usage.usage_source == UsageSource.UNAVAILABLE

        cost_native = Decimal("0")
        if (
            usage.cached_input_tokens > 0
            and profile.cached_input_price_per_1m is not None
        ):
            cost_native += (
                Decimal(usage.cached_input_tokens) * profile.cached_input_price_per_1m
            ) / Decimal("1000000")
            cost_native += (
                Decimal(usage.uncached_input_tokens) * profile.input_price_per_1m
            ) / Decimal("1000000")
        else:
            cost_native += (
                Decimal(usage.prompt_tokens) * profile.input_price_per_1m
            ) / Decimal("1000000")

        cost_native += (
            Decimal(usage.completion_tokens) * profile.output_price_per_1m
        ) / Decimal("1000000")

        return (
            (cost_native * self.fx_rate) if profile.currency == "USD" else cost_native
        ), is_incomplete

    def record_operation(
        self,
        request_id: str,
        operation_id: str,
        attempt: int,
        model_name: str,
        usage: TokenUsage,
    ) -> Optional[Transaction]:
        op_key = f"{request_id}:{operation_id}:{attempt}"
        if op_key in self.processed_operations:
            for t in self.transactions:
                if f"{t.request_id}:{t.operation_id}:{t.attempt}" == op_key:
                    return t
            return None

        cost_rub, is_incomplete = self._calculate_cost(model_name, usage)
        if self.current_balance < cost_rub:
            is_incomplete = True

        self.current_balance -= cost_rub
        profile = self.price_profiles[model_name]

        t = Transaction(
            timestamp=time.time(),
            request_id=request_id,
            operation_id=operation_id,
            attempt=attempt,
            model_name=model_name,
            cost_rub=cost_rub,
            usage=usage,
            fx_rate=self.fx_rate,
            price_profile_snapshot={
                "in": str(profile.input_price_per_1m),
                "out": str(profile.output_price_per_1m),
            },
            is_incomplete=is_incomplete,
        )
        self.transactions.append(t)
        self.processed_operations.add(op_key)
        return t

    def get_total_spent(self) -> Decimal:
        return sum(t.cost_rub for t in self.transactions)

    def get_stats(self) -> Dict:
        by_model, by_op = {}, {}
        incomplete = 0
        for t in self.transactions:
            by_model[t.model_name] = (
                by_model.get(t.model_name, Decimal("0")) + t.cost_rub
            )
            by_op[t.operation_id] = by_op.get(t.operation_id, Decimal("0")) + t.cost_rub
            if t.is_incomplete:
                incomplete += 1

        return {
            "initial_budget_rub": str(self.monthly_limit),
            "current_balance_rub": str(
                self.current_balance.quantize(Decimal("0.0001"))
            ),
            "total_spent_rub": str(self.get_total_spent().quantize(Decimal("0.0001"))),
            "transactions_count": len(self.transactions),
            "incomplete_transactions": incomplete,
            "spent_by_model": {
                k: str(v.quantize(Decimal("0.0001"))) for k, v in by_model.items()
            },
            "spent_by_operation": {
                k: str(v.quantize(Decimal("0.0001"))) for k, v in by_op.items()
            },
        }
