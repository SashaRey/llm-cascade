"""Eval-харнесс MVP CAMAS: латентность, стоимость, качество, экономия каскада.

Запуск: python eval/run_eval.py [--limit 24] [--out reports/mvp_eval_2026-12-15.json]

На каждый запрос датасета вызываются классификатор, воркер и арбитр;
качество считается эталонным матчингом (eval/matching.py), стоимость —
по рыночным тарифам OpenRouter через BudgetManager. Отчёт пишется в JSON-файл.
"""

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from agents.arbitrator import ArbitratorAgent
from agents.classifier import ClassifierAgent
from agents.worker import WorkerAgent
from core.budget import BudgetManager
from core.config import config
from eval.matching import score_answer

REPORT_DATE = "2026-12-15"
PER_CATEGORY = 8


def percentile(values, p):
    """Перцентиль методом ближайшего ранга (nearest-rank)."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, int(-(-p * len(ordered) // 1)))  # ceil(p * n)
    return ordered[rank - 1]


def latency_stats(values):
    if not values:
        return {"count": 0, "p50_ms": None, "p95_ms": None, "mean_ms": None}
    return {
        "count": len(values),
        "p50_ms": percentile(values, 0.50),
        "p95_ms": percentile(values, 0.95),
        "mean_ms": round(sum(values) / len(values), 1),
    }


def select_records(dataset_path, limit):
    records = [
        json.loads(line)
        for line in dataset_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    per_cat = max(1, limit // 3)
    selected, counts = [], {}
    for rec in records:
        cat = rec["category"]
        if counts.get(cat, 0) < per_cat:
            selected.append(rec)
            counts[cat] = counts.get(cat, 0) + 1
        if len(selected) >= limit:
            break
    return selected


def usage_dict(usage):
    if usage is None:
        return None
    return {
        "prompt_tokens": usage.prompt_tokens,
        "completion_tokens": usage.completion_tokens,
        "total_tokens": usage.total_tokens,
        "usage_source": usage.usage_source.value,
    }


def main():
    parser = argparse.ArgumentParser(description="Eval MVP CAMAS")
    parser.add_argument("--limit", type=int, default=24)
    parser.add_argument("--dataset", default=str(ROOT / "eval" / "dataset.jsonl"))
    parser.add_argument(
        "--out", default=str(ROOT / "reports" / f"mvp_eval_{REPORT_DATE}.json")
    )
    args = parser.parse_args()

    records = select_records(Path(args.dataset), args.limit)
    print(f"🔄 Eval: {len(records)} запросов из {args.dataset}")

    # Отдельный бюджет с большим лимитом, чтобы прогон не упёрся в месячный лимит
    budget = BudgetManager(
        monthly_limit_rub=10000.0, fx_rate_usd_rub=config.fx_rate_usd_rub
    )
    classifier = ClassifierAgent(budget_manager=budget)
    worker = WorkerAgent(budget_manager=budget)
    arbitrator = ArbitratorAgent()

    results = []
    for i, rec in enumerate(records, 1):
        request_id = f"eval_{rec['id']}"
        routing = classifier.classify(rec["query"], request_id)
        worker_resp = worker.generate(rec["query"], request_id=request_id, attempt=0)
        arbiter_resp = arbitrator.answer(
            rec["query"], request_id, budget_manager=budget
        )

        worker_score = score_answer(rec, worker_resp.content)
        arbiter_score = score_answer(rec, arbiter_resp.content)
        routed_resp = worker_resp if routing["tier"] == "simple" else arbiter_resp
        routed_score = worker_score if routing["tier"] == "simple" else arbiter_score

        results.append(
            {
                "id": rec["id"],
                "category": rec["category"],
                "query": rec["query"],
                "router_expected": rec["router_expected"],
                "router_actual": routing["tier"],
                "router_source": routing["source"],
                "routing_correct": (
                    routing["tier"] == "simple" and rec["router_expected"] == "worker"
                )
                or (
                    routing["tier"] == "complex"
                    and rec["router_expected"] == "arbitrator"
                ),
                "classifier_latency_ms": routing["latency_ms"],
                "classifier_usage": usage_dict(routing["usage"]),
                "worker": {
                    "latency_ms": worker_resp.latency_ms,
                    "score": worker_score,
                    "usage": usage_dict(worker_resp.usage),
                    "error": worker_resp.error,
                    "content": worker_resp.content,
                },
                "arbiter": {
                    "latency_ms": arbiter_resp.latency_ms,
                    "score": arbiter_score,
                    "usage": usage_dict(arbiter_resp.usage),
                    "error": arbiter_resp.error,
                    "content": arbiter_resp.content,
                },
                "routed_score": routed_score,
                "routed_model": routed_resp.model,
            }
        )
        print(
            f"✅ [{i}/{len(records)}] {rec['id']}: маршрут={routing['tier']} "
            f"(ожидался {rec['router_expected']}), "
            f"воркер={worker_score:.2f}, арбитр={arbiter_score:.2f}"
        )

    # Стоимость по операциям из бюджета (рыночные тарифы, курс из конфига)
    cost_by_op = {}
    for t in budget.transactions:
        cost_by_op[t.operation_id] = cost_by_op.get(t.operation_id, 0) + float(
            t.cost_rub
        )
    classifier_cost = cost_by_op.get("CLASSIFIER", 0.0)
    worker_cost = cost_by_op.get("WORKER_INITIAL", 0.0)
    arbiter_cost = cost_by_op.get("ARBITRATOR_DIRECT", 0.0)

    # Экономия: каскад (классификатор + выбранный тир) vs прямой арбитр на всех запросах.
    # Стоимость каскада суммируем точно по транзакциям каждого запроса.
    cost_by_request_op = {
        (t.request_id, t.operation_id): float(t.cost_rub) for t in budget.transactions
    }
    cascade_cost = classifier_cost
    for r in results:
        op = "WORKER_INITIAL" if r["router_actual"] == "simple" else "ARBITRATOR_DIRECT"
        cascade_cost += cost_by_request_op.get((f"eval_{r['id']}", op), 0.0)
    direct_cost = arbiter_cost
    savings_pct = (
        round((1 - cascade_cost / direct_cost) * 100, 2) if direct_cost > 0 else None
    )

    # Разбивка экономии по группам маршрутизации: на простых запросах каскад
    # выигрывает, на сложных платит overhead классификатора поверх арбитра
    breakdown = {}
    for tier, op in (("simple", "WORKER_INITIAL"), ("complex", "ARBITRATOR_DIRECT")):
        subset = [r for r in results if r["router_actual"] == tier]
        if not subset:
            continue
        clf = sum(
            cost_by_request_op.get((f"eval_{r['id']}", "CLASSIFIER"), 0.0)
            for r in subset
        )
        tier_cost = sum(
            cost_by_request_op.get((f"eval_{r['id']}", op), 0.0) for r in subset
        )
        direct_sub = sum(
            cost_by_request_op.get((f"eval_{r['id']}", "ARBITRATOR_DIRECT"), 0.0)
            for r in subset
        )
        cascade_sub = clf + tier_cost
        breakdown[f"{tier}_routed"] = {
            "queries": len(subset),
            "cascade_rub": round(cascade_sub, 6),
            "direct_arbiter_rub": round(direct_sub, 6),
            "savings_pct": (
                round((1 - cascade_sub / direct_sub) * 100, 2)
                if direct_sub > 0
                else None
            ),
        }

    # Ограничения эталонного матчинга: python_tests не исполняется (структурный
    # ноль), двойные нули требуют ручного разбора (возможны ложные нули)
    python_tests_ids = [
        rec["id"]
        for rec in records
        if any(p["match"]["type"] == "python_tests" for p in rec["expected_points"])
    ]
    double_zero_ids = [
        r["id"]
        for r in results
        if r["worker"]["score"] == 0 and r["arbiter"]["score"] == 0
    ]

    n = len(results)
    report = {
        "report_date": REPORT_DATE,
        "generated_at": date.today().isoformat(),
        "dataset": str(Path(args.dataset).relative_to(ROOT)),
        "queries_total": n,
        "models": {
            "classifier": config.classifier_model_name,
            "worker": config.worker_model_name,
            "arbiter": config.arbitrator_model_name,
        },
        "pricing": {
            "source": "OpenRouter market rates",
            "source_url": "https://openrouter.ai",
            "retrieved_at": REPORT_DATE,
            "fx_rate_usd_rub": config.fx_rate_usd_rub,
            "usd_per_1m_tokens": {
                config.worker_model_name: {"input": 0.0458, "output": 0.27},
                config.arbitrator_model_name: {"input": 0.40, "output": 1.20},
                config.classifier_model_name: {"input": 0.08, "output": 0.08},
            },
        },
        "latency_ms": {
            "classifier": latency_stats(
                [r["classifier_latency_ms"] for r in results if r["classifier_usage"]]
            ),
            "worker": latency_stats([r["worker"]["latency_ms"] for r in results]),
            "arbiter": latency_stats([r["arbiter"]["latency_ms"] for r in results]),
        },
        "quality": {
            "scorer": "eval/matching.py (эталонные expected_points)",
            "worker_mean": round(sum(r["worker"]["score"] for r in results) / n, 4),
            "arbiter_mean": round(sum(r["arbiter"]["score"] for r in results) / n, 4),
            "cascade_mean": round(sum(r["routed_score"] for r in results) / n, 4),
            "by_category": {
                cat: {
                    "worker_mean": round(
                        sum(
                            r["worker"]["score"]
                            for r in results
                            if r["category"] == cat
                        )
                        / max(1, sum(1 for r in results if r["category"] == cat)),
                        4,
                    ),
                    "arbiter_mean": round(
                        sum(
                            r["arbiter"]["score"]
                            for r in results
                            if r["category"] == cat
                        )
                        / max(1, sum(1 for r in results if r["category"] == cat)),
                        4,
                    ),
                }
                for cat in sorted({r["category"] for r in results})
            },
            "caveats": {
                "python_tests_queries": python_tests_ids,
                "double_zero_queries": double_zero_ids,
                "note": (
                    "python_tests не исполняется эталонным матчингом → структурный ноль; "
                    "двойные нули включают ложные нули матчинга (эхо-защита, границы слова). "
                    "Измеренное качество — нижняя оценка."
                ),
            },
        },
        "routing": {
            "accuracy": round(sum(r["routing_correct"] for r in results) / n, 4),
            "fallback_count": sum(r["router_source"] != "llm" for r in results),
        },
        "cost_rub": {
            "classifier_total": round(classifier_cost, 6),
            "worker_total": round(worker_cost, 6),
            "arbiter_total": round(arbiter_cost, 6),
            "cascade_total": round(cascade_cost, 6),
            "direct_arbiter_total": round(direct_cost, 6),
            "cascade_per_query": round(cascade_cost / n, 6),
            "direct_arbiter_per_query": round(direct_cost / n, 6),
            "savings_vs_direct_arbiter_pct": savings_pct,
            "breakdown_by_routed_tier": breakdown,
        },
        "errors": {
            "worker": sum(bool(r["worker"]["error"]) for r in results),
            "arbiter": sum(bool(r["arbiter"]["error"]) for r in results),
        },
        "results": results,
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(
        f"\n⚖️ Стоимость каскада: {cascade_cost:.4f} ₽ vs прямой арбитр: {direct_cost:.4f} ₽"
    )
    print(f"💰 Экономия: {savings_pct}%")
    print(
        f"📊 Качество: воркер {report['quality']['worker_mean']:.3f}, "
        f"арбитр {report['quality']['arbiter_mean']:.3f}, "
        f"каскад {report['quality']['cascade_mean']:.3f}"
    )
    print(f"✅ Отчёт сохранён: {out_path}")


if __name__ == "__main__":
    main()
