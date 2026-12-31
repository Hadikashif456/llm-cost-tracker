from datetime import datetime, timedelta
from tracker import CostTracker

def test_cost_and_budget():
    t = CostTracker(monthly_budget=50)
    t.record("gpt-4o-mini", 1_000_000, 1_000_000)
    assert abs(t.total_cost - 0.75) < 1e-9
    assert abs(t.budget_left - 49.25) < 1e-9

def test_prediction():
    t = CostTracker()
    start = datetime(2026, 12, 1)
    for d in range(10):
        t.record("claude-sonnet", 1_000_000, 0, when=start + timedelta(days=d))
    # $3/day for 10 days -> about $90 for a 30 day month
    pred = t.predict_month_bill(now=start + timedelta(days=10))
    assert 85 < pred < 95

def test_grouping():
    t = CostTracker()
    t.record("gpt-4o", 1_000_000, 0, feature="chat")
    t.record("gpt-4o-mini", 1_000_000, 0, feature="search")
    assert list(t.cost_by("feature"))[0] == "chat"

import pytest
from types import SimpleNamespace
from tracker import BudgetExceeded

def test_daily_budget_block():
    t = CostTracker(monthly_budget=100, daily_budget=0.50, mode="block")
    t.record("gpt-4o-mini", 1_000_000, 1_000_000)  # $0.75 today
    with pytest.raises(BudgetExceeded):
        t.guard()

def test_monthly_budget_warn_callback():
    seen = []
    t = CostTracker(monthly_budget=0.10, mode="warn", on_warning=seen.append)
    t.record("gpt-4o-mini", 1_000_000, 0)  # $0.15
    assert seen and "Monthly budget" in seen[0]
    t.guard()  # warn mode never raises

def test_wrap_openai_auto_records():
    t = CostTracker(monthly_budget=100)
    fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **kw: SimpleNamespace(model=kw["model"],
            usage=SimpleNamespace(prompt_tokens=1_000_000, completion_tokens=0)))))
    client = t.wrap_openai(fake)
    client.chat.completions.create(model="gpt-4o-mini-2024-07-18", messages=[])
    assert len(t.calls) == 1 and abs(t.total_cost - 0.15) < 1e-9

def test_wrap_anthropic_blocks_before_call():
    t = CostTracker(monthly_budget=0.01, mode="block")
    t.record("claude-sonnet", 1_000_000, 0)
    called = []
    fake = SimpleNamespace(messages=SimpleNamespace(
        create=lambda **kw: called.append(1)))
    client = t.wrap_anthropic(fake)
    with pytest.raises(BudgetExceeded):
        client.messages.create(model="claude-sonnet", messages=[])
    assert called == []  # blocked before sending, no money spent

def test_save_load_roundtrip(tmp_path):
    t = CostTracker(monthly_budget=50, daily_budget=5, mode="block")
    t.record("gpt-4o-mini", 1000, 500, feature="chat")
    p = tmp_path / "calls.json"
    t.save(p)
    back = CostTracker.load(p)
    assert back.daily_budget == 5 and back.mode == "block"
    assert len(back.calls) == 1 and back.calls[0].feature == "chat"
