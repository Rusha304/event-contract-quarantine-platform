from __future__ import annotations

from event_guardian.cli import app
from typer.testing import CliRunner

from scripts.generate_sample_data import main as generate_sample_data

runner = CliRunner()


def test_validate_command_runs():
    generate_sample_data()
    result = runner.invoke(app, ["validate", "examples/contracts/order_created_v1.json", "examples/events/invalid/order_created_amount_string.json"])
    assert result.exit_code == 0
    assert "wrong_type" in result.stdout


def test_compatibility_command_runs():
    generate_sample_data()
    result = runner.invoke(app, ["compatibility", "examples/contracts/order_created_v1.json", "examples/contracts/order_created_v2_breaking.json"])
    assert result.exit_code == 0
    assert "incompatible" in result.stdout
