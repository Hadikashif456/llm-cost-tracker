"""LLM cost tracker core: record AI calls, total the cost, predict the bill."""
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile

# price per 1M tokens (input, output) in USD; update as providers change
PRICES = {
    "gpt-4o": (2.50, 10.00),
    "gpt-4o-mini": (0.15, 0.60),
    "claude-sonnet": (3.00, 15.00),
    "claude-haiku": (0.80, 4.00),
    "gemini-flash": (0.10, 0.40),
}

@dataclass
class Call:
    model: str
    input_tokens: int
    output_tokens: int
    when: datetime = field(default_factory=datetime.now)
    feature: str = "default"

    @property
    def cost(self) -> float:
        pin, pout = PRICES.get(self.model, (0.0, 0.0))
        return self.input_tokens / 1e6 * pin + self.output_tokens / 1e6 * pout

class CostTracker:
    def __init__(self, monthly_budget: float = 100.0):
        self.calls: list[Call] = []
        self.monthly_budget = monthly_budget

    def record(self, model, input_tokens, output_tokens, feature="default", when=None):
        c = Call(model, input_tokens, output_tokens, when or datetime.now(), feature)
        self.calls.append(c)
        return c

    def save(self, path: str | Path) -> None:
        """Replace a local snapshot only after writing it in full."""
        path = Path(path)
        history = {
            "monthly_budget": self.monthly_budget,
            "calls": [{**asdict(c), "when": c.when.isoformat()} for c in self.calls],
        }
        temp = NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False)
        try:
            with temp:
                json.dump(history, temp, ensure_ascii=False, allow_nan=False)
            Path(temp.name).replace(path)
        finally:
            Path(temp.name).unlink(missing_ok=True)

    @classmethod
    def load(cls, path: str | Path) -> "CostTracker":
        """Restore the budget and calls from a snapshot created by save()."""
        history = json.loads(Path(path).read_text(encoding="utf-8"))
        tracker = cls(monthly_budget=history["monthly_budget"])
        for call in history["calls"]:
            call["when"] = datetime.fromisoformat(call["when"])
            tracker.calls.append(Call(**call))
        return tracker

    @property
    def total_cost(self) -> float:
        return sum(c.cost for c in self.calls)

    @property
    def budget_left(self) -> float:
        return self.monthly_budget - self.total_cost

    def cost_by(self, key: str) -> dict:
        out = {}
        for c in self.calls:
            k = getattr(c, key)
            out[k] = out.get(k, 0.0) + c.cost
        return dict(sorted(out.items(), key=lambda x: -x[1]))

    def predict_month_bill(self, now=None) -> float:
        """At the current speed, what will this month cost in total?"""
        if not self.calls:
            return 0.0
        now = now or datetime.now()
        first = min(c.when for c in self.calls)
        days_used = max((now - first).total_seconds() / 86400, 1.0)
        per_day = self.total_cost / days_used
        return per_day * 30

    def summary(self) -> dict:
        return {
            "calls": len(self.calls),
            "total_cost": round(self.total_cost, 4),
            "budget": self.monthly_budget,
            "budget_left": round(self.budget_left, 4),
            "predicted_month_bill": round(self.predict_month_bill(), 2),
            "by_model": {k: round(v, 4) for k, v in self.cost_by("model").items()},
            "by_feature": {k: round(v, 4) for k, v in self.cost_by("feature").items()},
        }
