"""LLM cost tracker: record AI calls, guard your budget, predict the bill.

Your AI app cannot burn your money while you sleep.

Quick start (auto-record, two lines):

    from tracker import CostTracker

    tracker = CostTracker(monthly_budget=100, daily_budget=5, mode="block")
    client = tracker.wrap_openai(OpenAI())      # or tracker.wrap_anthropic(...)
    client.chat.completions.create(model="gpt-4o-mini", messages=[...])

Every call is recorded. When the daily or monthly budget is used up,
mode="warn" calls your warning function and mode="block" raises
BudgetExceeded before the next call goes out.
"""
import json
import warnings
from dataclasses import asdict, dataclass, field
from datetime import datetime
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


def _price_for(model: str):
    """Exact match, else longest known name the model starts with.

    Real model ids look like "gpt-4o-mini-2024-07-18" or
    "claude-3-5-sonnet-20241022", so prefix matching keeps them priced.
    """
    if model in PRICES:
        return PRICES[model]
    matches = [name for name in PRICES if model.startswith(name)]
    if matches:
        return PRICES[max(matches, key=len)]
    if "claude" in model and "sonnet" in model:
        return PRICES["claude-sonnet"]
    if "claude" in model and "haiku" in model:
        return PRICES["claude-haiku"]
    return (0.0, 0.0)


class BudgetExceeded(Exception):
    """Raised in block mode when a budget is used up, before the call."""


@dataclass
class Call:
    model: str
    input_tokens: int
    output_tokens: int
    when: datetime = field(default_factory=datetime.now)
    feature: str = "default"

    @property
    def cost(self) -> float:
        pin, pout = _price_for(self.model)
        return self.input_tokens / 1e6 * pin + self.output_tokens / 1e6 * pout


class CostTracker:
    def __init__(
        self,
        monthly_budget: float = 100.0,
        daily_budget: float | None = None,
        mode: str = "warn",
        on_warning=None,
    ):
        if mode not in ("warn", "block"):
            raise ValueError('mode must be "warn" or "block"')
        self.calls: list[Call] = []
        self.monthly_budget = monthly_budget
        self.daily_budget = daily_budget
        self.mode = mode
        self.on_warning = on_warning
        self._warned: set[str] = set()

    # -- recording ------------------------------------------------------
    def record(self, model, input_tokens, output_tokens, feature="default", when=None):
        c = Call(model, input_tokens, output_tokens, when or datetime.now(), feature)
        self.calls.append(c)
        self._check_after(c)
        return c

    # -- budget guard ---------------------------------------------------
    def cost_today(self, now=None) -> float:
        today = (now or datetime.now()).date()
        return sum(c.cost for c in self.calls if c.when.date() == today)

    def cost_this_month(self, now=None) -> float:
        now = now or datetime.now()
        return sum(
            c.cost
            for c in self.calls
            if c.when.year == now.year and c.when.month == now.month
        )

    def budget_status(self, now=None) -> dict:
        now = now or datetime.now()
        today = self.cost_today(now)
        month = self.cost_this_month(now)
        return {
            "today_cost": round(today, 4),
            "daily_budget": self.daily_budget,
            "daily_left": None
            if self.daily_budget is None
            else round(self.daily_budget - today, 4),
            "month_cost": round(month, 4),
            "monthly_budget": self.monthly_budget,
            "monthly_left": round(self.monthly_budget - month, 4),
            "over_daily": self.daily_budget is not None and today >= self.daily_budget,
            "over_monthly": month >= self.monthly_budget,
        }

    def _over(self, now=None) -> str | None:
        s = self.budget_status(now)
        if s["over_daily"]:
            return (
                f"Daily budget used up: ${s['today_cost']:.2f} "
                f"of ${self.daily_budget:.2f} today."
            )
        if s["over_monthly"]:
            return (
                f"Monthly budget used up: ${s['month_cost']:.2f} "
                f"of ${self.monthly_budget:.2f} this month."
            )
        return None

    def guard(self) -> None:
        """Call before an AI call. Blocks in block mode, warns in warn mode."""
        msg = self._over()
        if not msg:
            return
        if self.mode == "block":
            raise BudgetExceeded(msg + " Call blocked before it was sent.")
        self._warn(msg)

    def _warn(self, msg: str) -> None:
        key = msg.split(":")[0] + datetime.now().date().isoformat()
        if key in self._warned:
            return
        self._warned.add(key)
        if self.on_warning:
            self.on_warning(msg)
        else:
            warnings.warn(msg, stacklevel=3)

    def _check_after(self, call: Call) -> None:
        msg = self._over(call.when)
        if msg and self.mode == "warn":
            self._warn(msg)

    # -- auto-record wrappers (no SDK needed, duck-typed) ---------------
    def wrap_openai(self, client, feature="default"):
        """Wrap an OpenAI client: chat.completions.create auto-records."""
        tracker = self
        real_create = client.chat.completions.create

        def create(*args, **kwargs):
            tracker.guard()
            response = real_create(*args, **kwargs)
            usage = getattr(response, "usage", None)
            if usage is not None:
                tracker.record(
                    kwargs.get("model") or getattr(response, "model", "unknown"),
                    getattr(usage, "prompt_tokens", 0) or 0,
                    getattr(usage, "completion_tokens", 0) or 0,
                    feature=feature,
                )
            return response

        client.chat.completions.create = create
        return client

    def wrap_anthropic(self, client, feature="default"):
        """Wrap an Anthropic client: messages.create auto-records."""
        tracker = self
        real_create = client.messages.create

        def create(*args, **kwargs):
            tracker.guard()
            response = real_create(*args, **kwargs)
            usage = getattr(response, "usage", None)
            if usage is not None:
                tracker.record(
                    kwargs.get("model") or getattr(response, "model", "unknown"),
                    getattr(usage, "input_tokens", 0) or 0,
                    getattr(usage, "output_tokens", 0) or 0,
                    feature=feature,
                )
            return response

        client.messages.create = create
        return client

    # -- save / load (local JSON) ---------------------------------------
    def save(self, path: str | Path) -> None:
        """Replace a local snapshot only after writing it in full."""
        path = Path(path)
        history = {
            "monthly_budget": self.monthly_budget,
            "daily_budget": self.daily_budget,
            "mode": self.mode,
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
        tracker = cls(
            monthly_budget=history["monthly_budget"],
            daily_budget=history.get("daily_budget"),
            mode=history.get("mode", "warn"),
        )
        for call in history["calls"]:
            call["when"] = datetime.fromisoformat(call["when"])
            tracker.calls.append(Call(**call))
        return tracker

    # -- totals ----------------------------------------------------------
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
            "budget_status": self.budget_status(),
            "by_model": {k: round(v, 4) for k, v in self.cost_by("model").items()},
            "by_feature": {k: round(v, 4) for k, v in self.cost_by("feature").items()},
        }
