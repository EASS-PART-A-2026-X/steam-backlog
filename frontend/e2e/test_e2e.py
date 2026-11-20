import uuid

from playwright.sync_api import Page, expect


def test_create_reload_and_delete_game(page: Page, base_url: str):
    unique_title = f"E2E Test Game {uuid.uuid4().hex[:8]}"

    page.goto(base_url)
    expect(page.get_by_role("heading", name="Steam Smart Store & Discovery")).to_be_visible(
        timeout=15000
    )

    page.get_by_label("Title *").fill(unique_title)
    page.get_by_role("button", name="Add Game").click()

    expander = page.locator("[data-testid='stExpander']", has_text=unique_title)
    expect(expander).to_be_visible(timeout=15000)

    # Reload to confirm persistence in SQLite
    page.reload()
    expander = page.locator("[data-testid='stExpander']", has_text=unique_title)
    expect(expander).to_be_visible(timeout=15000)

    # Expand card and delete the test record
    expander.locator("summary").click()
    expander.get_by_role("button", name="Delete Game").click()

    expect(page.locator("[data-testid='stExpander']", has_text=unique_title)).to_have_count(
        0, timeout=15000
    )
