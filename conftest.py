"""Root conftest — the SINGLE session-scoped Playwright instance for the monorepo.

Why this exists (a real cross-suite failure, 2026-12-03): Playwright's sync API
drives an asyncio loop in the main thread for the whole lifetime of its context
manager. Project 01's session-scoped `sync_playwright()` stays suspended at
`yield` until session end, so project 02's own session fixture — entering a
SECOND sync_playwright context in the same process — hit
"It looks like you are using Playwright Sync API inside the asyncio loop".
Fix: exactly one session-scoped browser fixture, defined here at the root, so
both UI projects share it (pytest resolves fixtures from root conftest by name).
"""
import pytest
from playwright.sync_api import sync_playwright


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True, args=["--no-sandbox"])
        yield b
        b.close()
