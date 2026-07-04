import sys
from pathlib import Path
from subprocess import run

ROOT = Path(__file__).resolve().parents[1]
for filename, producer in [
    ("order_created_amount_string.json", "order-service"),
    ("payment_completed_invalid_status.json", "payment-service"),
    ("user_registered_invalid_email.json", "user-service"),
    ("inventory_reserved_missing_sku.json", "inventory-service"),
]:
    run([sys.executable, "-m", "event_guardian.cli", "send-event", "--file", str(ROOT / "examples/events/invalid" / filename), "--producer", producer], check=True)
