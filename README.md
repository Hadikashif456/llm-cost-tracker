# LLM Cost Tracker

Know what your AI app really costs, before the bill surprises you.

Developers pay OpenAI, Anthropic, and Google per token, but the bill only
shows up at the end of the month. This tool records every AI call in your
app, shows the cost with clean graphics, and predicts this month's bill at
your current speed.

## What it does

- Records each AI call: model, input tokens, output tokens, feature name
- Knows the price of common models and totals your cost
- Shows budget left, cost by model, and cost by feature
- Predicts the full month bill from your current speed, with a warning
  before you cross your budget
- Runs on your own laptop. Your data stays with you

## Quick start

```python
from tracker import CostTracker

tracker = CostTracker(monthly_budget=100)

tracker.record("claude-sonnet", input_tokens=420_000, output_tokens=90_000, feature="chat")
tracker.record("gpt-4o-mini", input_tokens=800_000, output_tokens=200_000, feature="search")

print(tracker.summary())
# {'calls': 2, 'total_cost': 2.85, 'budget': 100, 'budget_left': 97.15,
#  'predicted_month_bill': ..., 'by_model': {...}, 'by_feature': {...}}
```

Open `dashboard.html` in your browser to see the demo dashboard: budget
ring, cost bars, and the predicted bill.

## Keep history across restarts

Save your budget and recorded calls to a local file. In a later Python
session, load the file before recording more calls.

```python
tracker.save("calls.json")

# After restarting Python
from tracker import CostTracker

tracker = CostTracker.load("calls.json")
print(tracker.summary())
```

Each save replaces the snapshot. Keep it private and save again after adding
calls. Costs use the current price table. The HTML dashboard still uses demo data.

## Roadmap

- [ ] Auto-record real OpenAI and Anthropic calls with two lines of code
- [ ] Live dashboard fed by your real data
- [ ] Chrome extension that shows usage where AI tools hide it
- [ ] Budget alerts before the bill explodes

## Contributing

Issues marked `good first issue` are a friendly place to start. See
[CONTRIBUTING.md](CONTRIBUTING.md).

If this project helped you, please give it a star. It helps more people find it.

## License

MIT
