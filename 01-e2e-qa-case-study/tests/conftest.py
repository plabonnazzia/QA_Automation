"""Shared fixtures for the BookHaven E2E suite.

Key design decisions (explained in docs/technical-learning-guide.md):
- The app is booted on an ephemeral port inside the session fixture, so the
  suite is self-contained and cannot collide with a manually-run server.
- Each test gets a FRESH browser context -> fresh cookie jar -> fresh Flask
  session. Tests are therefore isolated from each other's login/cart state.
- `signup` is a helper fixture: unique emails per test avoid cross-test
  data coupling on the shared users table.
"""
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from playwright.sync_api import Page, expect, sync_playwright

from bookhaven.boot import boot_app

EVIDENCE_DIR = Path(__file__).resolve().parents[1] / "reports" / "evidence"


@pytest.fixture(scope="session")
def base_url():
    running = boot_app()
    yield running.url
    running.stop()



@pytest.fixture
def page(browser) -> Page:
    context = browser.new_context()
    p = context.new_page()
    yield p
    context.close()


@pytest.fixture
def signup(page: Page, base_url):
    """Register + log in a unique user; returns the email used."""
    def _signup(prefix: str = "reader", password: str = "Sup3rSecret!") -> str:
        email = f"{prefix}_{uuid.uuid4().hex[:8]}@example.com"
        page.goto(f"{base_url}/register")
        page.get_by_test_id("register-name").fill(f"{prefix.title()} Tester")
        page.get_by_test_id("register-email").fill(email)
        page.get_by_test_id("register-password").fill(password)
        page.get_by_test_id("register-submit").click()
        page.get_by_test_id("login-email").wait_for()
        page.get_by_test_id("login-email").fill(email)
        page.get_by_test_id("login-password").fill(password)
        page.get_by_test_id("login-submit").click()
        expect(page.get_by_test_id("nav-user")).to_be_visible()
        return email
    return _signup


@pytest.fixture
def evidence(page: Page):
    """Save a screenshot of the *actual* UI state into reports/evidence/.
    Used by the defect-reproduction tests so every bug report ships with a
    real captured image."""
    def _shot(name: str):
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(EVIDENCE_DIR / f"{name}.png"), full_page=True)
    return _shot

