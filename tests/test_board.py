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
                assert "linear-gradient" in page.locator("#desk").evaluate(
                    "element => getComputedStyle(element).backgroundImage"
                )
                first_folder = page.locator(".folder").first.bounding_box()
                assert first_folder is not None
                page.mouse.move(first_folder["x"] - 40, first_folder["y"] + 50)
                page.mouse.move(first_folder["x"] + 90, first_folder["y"] + 50, steps=10)
                sway = page.locator(".folder").evaluate_all(
                    "elements => elements.map(element => element.style.getPropertyValue('--sway'))"
                )
                assert any(value and abs(float(value.removesuffix("deg"))) > 0.1 for value in sway)
                page.locator(".folder").first.click()
                assert page.locator("#scrim.open .link").count() > 0
                page.keyboard.press("Escape")
                page.locator("#search").fill(links[0]["name"])
                assert page.locator("#desk .link").count() > 0
                assert "clothesline" not in page.locator("#desk").get_attribute("class")
                assert page.locator("#submit-form").count() == 0
            finally:
                browser.close()
    finally:
        server.shutdown()
