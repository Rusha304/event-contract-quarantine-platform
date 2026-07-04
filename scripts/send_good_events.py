import sys
from pathlib import Path
from subprocess import run

ROOT = Path(__file__).resolve().parents[1]
for filename, producer in [
    ("order_created_valid.json", "order-service"),
    ("payment_completed_valid.json", "payment-service"),
    ("user_registered_valid.json", "user-service"),
    ("inventory_reserved_valid.json", "inventory-service"),
]:
    run([sys.executable, "-m", "event_guardian.cli", "send-event", "--file", str(ROOT / "examples/events/valid" / filename), "--producer", producer], check=True)
