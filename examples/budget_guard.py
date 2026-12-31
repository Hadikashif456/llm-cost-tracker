"""Budget guard demo with a fake client. No API key, no money spent."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tracker import BudgetExceeded, CostTracker

tracker = CostTracker(monthly_budget=100, daily_budget=0.20, mode="block")

fake_openai = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
    create=lambda **kw: SimpleNamespace(
        model=kw["model"],
        usage=SimpleNamespace(prompt_tokens=1_000_000, completion_tokens=0)))))
client = tracker.wrap_openai(fake_openai, feature="chat")

client.chat.completions.create(model="gpt-4o-mini", messages=[])  # $0.15 recorded
print("After 1 call:", tracker.budget_status())
try:
    client.chat.completions.create(model="gpt-4o-mini", messages=[])  # over daily
    client.chat.completions.create(model="gpt-4o-mini", messages=[])
except BudgetExceeded as e:
    print("Blocked:", e)
