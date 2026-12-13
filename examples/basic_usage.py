"""Basic usage: record calls, print the summary."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tracker import CostTracker

tracker = CostTracker(monthly_budget=100)
tracker.record("claude-sonnet", input_tokens=420_000, output_tokens=90_000, feature="chat")
tracker.record("gpt-4o-mini", input_tokens=800_000, output_tokens=200_000, feature="search")

summary = tracker.summary()
for key, value in summary.items():
    print(f"{key}: {value}")
