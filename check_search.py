"""Optional Playwright check against the reviewed Support Route fixture."""

import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch()
    rows = json.loads(Path("reviewed.json").read_text())
    fixture = "copyleftdev/hunch-support-route"
    old = next(r for r in rows if r["address"] == fixture + "@v1.0.0")
    for width in [1280, 390, 320]:
        page = browser.new_page(
            viewport={"width": width, "height": 900},
            permissions=["clipboard-read", "clipboard-write"],
        )
        page.goto(sys.argv[1])
        page.wait_for_selector("#copy", timeout=5000)
        for query in [
            "v1.0.0",
            "1.0.0",
            old["address"].upper(),
            old["address"].replace("@v", "@"),
            old["recipe"],
        ]:
            page.fill("#query", query)
            assert page.input_value("#version") == "v1.0.0", query
            page.click(f'#list button[data-name="{fixture}"]')
            assert "0.925" in page.inner_text("#rules")
            for mode, prefix in [
                ("project", f"hunch add {old['address']}"),
                (
                    "standalone",
                    f"hunch install {old['address']} copyleftdev+hunch-support-route+v1.0.0.json",
                ),
            ]:
                page.select_option("#mode", mode, timeout=2000)
                page.click("#copy")
                page.locator("#copy", has_text="Copied").wait_for(timeout=3000)
                assert (
                    page.evaluate("navigator.clipboard.readText()")
                    == f"{prefix} --commit {old['commit']} --sha256 {old['artifact']}"
                )
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.fill("#query", fixture + "@v1.0.9")
        assert not page.is_visible("#copy")
        page.fill("#query", "")
        assert page.input_value("#version") == "v1.1.0"
        print(width, "passed")
        page.close()

    page = browser.new_page()
    recipe = "recipe-name@1.0.0"
    package = "hunch-support-route@1.0.0"
    latest = next(r for r in rows if r["address"] == fixture + "@v1.1.0")
    releases = [dict(old, recipe=recipe), dict(latest, recipe=package)]
    catalog = {"updated": "2026-01-01T00:00:00Z", "releases": releases}
    page.route("**/catalog.json", lambda route: route.fulfill(json=catalog))
    page.goto(sys.argv[1])
    page.wait_for_selector("#copy", timeout=5000)
    page.fill("#query", recipe)
    assert page.is_visible("#copy"), page.inner_text("#count")
    assert page.inner_text("#revision") == recipe
    page.fill("#query", package)
    assert page.inner_text("#count") == "1 playbook · 2 releases"
    assert old["address"] in page.inner_text("#command")
    page.click("#list button")
    assert old["address"] in page.inner_text("#command")
    print("exact recipe and package collision passed")
    browser.close()
