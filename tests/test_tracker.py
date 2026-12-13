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
