import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import pytest
from playwright.sync_api import sync_playwright


@pytest.mark.browser
def test_visitors_can_browse_but_not_edit():
    root = Path(__file__).resolve().parents[1]
    links = json.loads((root / "links.json").read_text())
    assert links
    assert all((root / link["image"]).is_file() for link in links)

    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(root))
    )
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path="/opt/fortress/tilion-fortress/tilion",
                headless=True,
                args=["--no-sandbox"],
            )
            try:
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{server.server_port}/")
                page.wait_for_function(
                    f'document.querySelector("#count").textContent === "{len(links)} links"'
                )
                assert page.locator(".folder").count() == len(
                    {link["folder"] for link in links}
                )
                page.locator(".folder").first.click()
                assert page.locator("#scrim.open .link").count() > 0
                page.keyboard.press("Escape")
                page.locator("#search").fill(links[0]["name"])
                assert page.locator("#desk .link").count() > 0
                assert page.locator("#submit-form").count() == 0
            finally:
                browser.close()
    finally:
        server.shutdown()
