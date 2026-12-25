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

def test_save_and_load_history(tmp_path):
    path = tmp_path / "calls.json"
    start = datetime(2026, 1, 1, 9, 30, 0, 123456)
    tracker = CostTracker(monthly_budget=75)
    tracker.record("gpt-4o", 20000, 1000, "résumé", when=start)
    tracker.record("claude-sonnet", 1000, 500, when=start + timedelta(days=1))
    tracker.save(path)

    restored = CostTracker.load(path)
    assert restored.calls == tracker.calls
    assert restored.monthly_budget == 75
    assert restored.total_cost == tracker.total_cost
    assert restored.budget_left == tracker.budget_left
    assert restored.cost_by("feature") == tracker.cost_by("feature")
    now = start + timedelta(days=5)
    assert restored.predict_month_bill(now) == tracker.predict_month_bill(now)

    restored.record("gpt-4o-mini", 300, 50)
    restored.save(path)
    assert CostTracker.load(path).calls == restored.calls

def test_empty_history(tmp_path):
    path = str(tmp_path / "empty.json")
    tracker = CostTracker(monthly_budget=0)
    tracker.save(path)
    assert CostTracker.load(path).summary() == tracker.summary()

def test_failed_save_keeps_previous_snapshot(tmp_path):
    import pytest

    path = tmp_path / "calls.json"
    tracker = CostTracker(monthly_budget=40)
    tracker.save(path)
    tracker.monthly_budget = float("nan")
    with pytest.raises(ValueError):
        tracker.save(path)
    assert CostTracker.load(path).monthly_budget == 40
    assert list(tmp_path.iterdir()) == [path]
