# LLM Cost Tracker

**Your AI app cannot burn your money while you sleep.**

Know what your AI app really costs, before the bill surprises you.
Set a daily and monthly budget. Every OpenAI or Anthropic call is
recorded automatically. When the budget is used up, you get a warning,
or the next call is blocked before it is sent.

Runs on your own laptop. No account, no server, your data stays with you.

## Quick start: budget guard in two lines

```python
from openai import OpenAI
from tracker import CostTracker

tracker = CostTracker(monthly_budget=100, daily_budget=5, mode="block")
client = tracker.wrap_openai(OpenAI())

client.chat.completions.create(model="gpt-4o-mini", messages=[...])
print(tracker.budget_status())
# {'today_cost': ..., 'daily_left': ..., 'monthly_left': ..., ...}
```

Anthropic works the same way:

```python
from anthropic import Anthropic

client = tracker.wrap_anthropic(Anthropic())
client.messages.create(model="claude-sonnet", max_tokens=500, messages=[...])
```

## Warn or block

- `mode="warn"` — you get a warning (or your own `on_warning` function
  runs, so you can send yourself a message). Calls keep going.
- `mode="block"` — the next call raises `BudgetExceeded` **before** it
  is sent. No money is spent on a blocked call.

## What it does

- Auto-records OpenAI and Anthropic calls with two lines of code
- Daily and monthly budget guard: warn or block
- Knows the price of common models, including dated ids like
  `gpt-4o-mini-2024-07-18`
- Budget left, cost by model, cost by feature
- Predicts the full month bill from your current speed
- Saves to a local JSON file and loads it back

```python
tracker.save("calls.json")
tracker = CostTracker.load("calls.json")
```

## Manual recording

```python
tracker = CostTracker(monthly_budget=100)
tracker.record("claude-sonnet", input_tokens=420_000, output_tokens=90_000, feature="chat")
print(tracker.summary())
```

Open `dashboard.html` in your browser to see the demo dashboard: budget
ring, cost bars, and the predicted bill. Demo numbers are labelled demo.

Try the guard with no API key and no money spent:

```bash
python examples/budget_guard.py
```

## Roadmap

- [x] Auto-record real OpenAI and Anthropic calls with two lines of code
- [x] Budget guard: daily/monthly, warn or block
- [ ] Live dashboard fed by your real data
- [ ] Chrome extension that shows usage where AI tools hide it

## Contributing

Issues marked `good first issue` are a friendly place to start. See
[CONTRIBUTING.md](CONTRIBUTING.md).

If this project helped you, please give it a star. It helps more people find it.

## License

MIT
