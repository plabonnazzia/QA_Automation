"""Fixtures for the NimbusBank POM suite.

Design notes:
- The server boots per pytest session on an ephemeral port (port 0), so
  parallel/CI runs never collide and lockout state starts clean.
- Each test gets a fresh browser context -> fresh session cookie.
- Login fixtures return a *page object*, so tests start from the domain
  ("alice lands on her accounts page"), not from URLs.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from playwright.sync_api import Browser, Page, sync_playwright

from nimbusbank.boot import boot_app
from pages.accounts import AccountsPage
from pages.login import LoginPage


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
def login_page(page: Page, base_url) -> LoginPage:
    return LoginPage(page, base_url).open()


@pytest.fixture
def alice_page(page: Page, base_url, login_page) -> AccountsPage:
    return login_page.login("alice", "alice-pass-123")


@pytest.fixture
def bob_page(page: Page, base_url, login_page) -> AccountsPage:
    return login_page.login("bob", "bob-pass-456")
