"""Smoke check: every target app must boot before any suite runs."""
import sys
from pathlib import Path

PROJECTS = {
    "01-e2e-qa-case-study": ("bookhaven.server", "create_app"),
    "02-web-portal-automation-pom": ("nimbusbank.server", "create_app"),
    "03-api-db-validation": ("taskflow.main", "create_app"),
}

for proj, (mod_path, attr) in PROJECTS.items():
    sys.path.insert(0, str(Path("/home/user") / proj))
    module = __import__(mod_path, fromlist=[attr])
    app = getattr(module, attr)()
    print(f"{proj}: {mod_path}.{attr}() -> {type(app).__name__} OK")
    sys.path.pop(0)

sys.path.insert(0, str(Path("/home/user") / "04-ai-assisted-regression-workflow"))
from quote_engine import apply_discount, compute_total  # noqa: E402
assert apply_discount(4495, "silver") == 450
assert compute_total([{"price_cents": 4495, "qty": 1}], tax_bp=825, tier="silver")["total"] == 4379
print("04-ai-assisted-regression-workflow: quote_engine sanity OK")
