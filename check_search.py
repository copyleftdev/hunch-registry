"""Playwright checks with a controlled catalog based on Support Route."""

import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch()
    rows = json.loads(Path("reviewed.json").read_text())
    fixture = "copyleftdev/hunch-support-route"
    old = next(r for r in rows if r["address"] == fixture + "@v1.0.0")
    latest = next(r for r in rows if r["address"] == fixture + "@v1.1.0")
    discovery = {
        "description": "Check <b>README</b> and CLI help.",
        "category": "Documentation",
        "keywords": ["guide", "audit", "v9.9.9", "9.9.9", "support"],
        "examples": 8,
    }
    docs = dict(old, address="demo/manual@v2.0.0", recipe="lint@1", discovery=discovery)
    newer = dict(
        latest,
        address="demo/manual@v2.1.0",
        recipe="lint@2",
        discovery=dict(
            description="Review notes", category="Docs", keywords=[], examples=0
        ),
    )
    catalog = {
        "updated": "2026-01-01T00:00:00Z",
        "releases": [
            dict(old, policy=json.loads(old["policy_text"])),
            latest,
            newer,
            docs,
        ],
    }
    page = browser.new_page()
    page.clock.set_fixed_time("2026-01-01T00:00:00Z")
    page.route(
        "**/catalog.json", lambda route: route.fulfill(json=dict(catalog, updated=value))
    )
    for value in [
        "2026-01-01T00:00:01Z", "bad date", None,
        "2025-02-30T00:00:00Z", "2025-01-01T00:00:00",
    ]:
        page.goto(sys.argv[1])
        page.wait_for_selector("#copy", timeout=5000)
        assert "age unknown" in page.inner_text("#updated"), value

    page.close()
    for width in [1280, 390, 320]:
        page = browser.new_page(
            viewport={"width": width, "height": 900},
            permissions=["clipboard-read", "clipboard-write"],
        )
        page.route("**/catalog.json", lambda route: route.fulfill(json=catalog))
        page.clock.install(time="2026-01-01T00:01:00Z")
        page.goto(sys.argv[1])
        page.wait_for_selector("#copy", timeout=5000)
        stamp = "Updated 2026-01-01 00:00 UTC"
        assert page.locator('a[href="#security"]').count() == 1
        assert set(page.locator('#security a').evaluate_all('links => links.map(a => a.href)')) == {
            f'https://github.com/copyleftdev/hunch-{slug}/releases/tag/v1.0.0'
            for slug in ('owasp-triage', 'api-triage', 'llm-triage', 'supply-governance', 'finding-dedupe')
        }
        assert page.inner_text("#updated") == stamp + " · 1m ago"
        page.clock.fast_forward(60_000)
        assert page.inner_text("#updated") == stamp + " · 2m ago"
        assert page.is_visible("code#refresh")
        assert "read-only, CLI alpha 7)" in page.inner_text("#detail")
        assert "read-only" in page.inner_text("#detail").lower()
        assert page.inner_text("#refresh") == f"hunch search --refresh {fixture} --status"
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
        assert not page.is_visible("#refresh")
        page.fill("#query", "")
        assert page.input_value("#version") == "v1.1.0"
        for query in [
            "README vs CLI help",
            "check documentation against CLI help",
            "a an the for to with and of in guide, demo-lint",
        ]:
            page.fill("#query", query)
            assert page.inner_text("#count") == "1 playbook · 1 release", query
            assert docs["address"] in page.inner_text("#command"), query
        page.fill("#query", "support")
        assert page.inner_text("#count") == "1 playbook · 2 releases"
        for query in [
            "readm",
            "guide missing",
            "vs the",
            "guide/audit",
            "guide@audit",
            "v9.9.9",
            "9.9.9",
            "guide 9.9.9",
        ]:
            page.fill("#query", query)
            assert not page.is_visible("#copy"), query
        page.fill("#query", "guide")
        assert page.inner_text("#refresh") == "hunch search --refresh demo/manual --status"
        assert not page.locator("#detail b, #refresh *").count()
        for value in [discovery["description"], "Documentation", "audit", "8 examples"]:
            assert value in page.inner_text("#detail"), value
        assert page.locator('#mode option[value="try"]').count() == 1
        page.select_option("#mode", "try")
        help_text = page.inner_text("#mode-help").lower()
        assert "alpha 7" in help_text and "local" in help_text
        page.click("#copy")
        page.locator("#copy", has_text="Copied").wait_for(timeout=3000)
        assert page.evaluate("navigator.clipboard.readText()") == (
            f"hunch try {docs['address']} --commit {docs['commit']}"
            f" --sha256 {docs['artifact']}"
        )
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        for switch in ["version", "playbook"]:
            if switch == "version":
                page.select_option("#version", "v2.1.0")
                assert "Review notes" in page.inner_text("#detail")
                assert "0 examples" in page.inner_text("#detail")
            else:
                page.select_option("#version", "v2.0.0")
                page.select_option("#mode", "try")
                page.fill("#query", fixture)
                assert not page.is_visible("#discovery")
            assert not page.locator('#mode option[value="try"]').count()
            assert "README" not in page.inner_text("#detail")
            assert page.inner_text("#command").startswith("hunch add ")
            assert page.inner_text("#copy") == "Copy command"
        catalog["releases"].extend(
            dict(newer, address=f"demo/manual@v2.{n}.0", recipe="lint@3")
            for n in [2, 10]
        )
        page.reload()
        page.wait_for_selector("#copy", timeout=5000)
        page.fill("#query", "lint")
        assert page.input_value("#version") == "v2.10.0"
        assert page.locator("#version option").first.inner_text() == "v2.10.0"
        page.fill("#query", "demo/manual@v2.2.0")
        page.click("#list button")
        assert page.input_value("#version") == "v2.2.0"
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        del catalog["releases"][-2:]
        print(width, "passed")
        page.close()

    page = browser.new_page()
    recipe = "recipe-name@1.0.0"
    package = "hunch-support-route@1.0.0"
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
