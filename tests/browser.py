"""Run on a disposable demo database only. Creates accounts and orders."""

import os
from uuid import uuid4

from playwright.sync_api import sync_playwright

base = os.getenv("URL", "http://127.0.0.1:8000")
errors = []


def visit(page, path):
    response = page.goto(base + path)
    assert response.ok, (path, response.status)


def inspect(page, name, mobile):
    page.wait_for_load_state("load")
    page.wait_for_timeout(160)
    width = page.evaluate("document.documentElement.scrollWidth")
    if width > page.viewport_size["width"]:
        errors.append((name, width))
    if os.getenv("SNAPS"):
        page.screenshot(
            path=f"docs/{name}{'-mobile' if mobile else ''}.png", full_page=True
        )


def register_browser(b, width):
    p = b.new_page(viewport=dict(width=width, height=900))
    p.set_default_timeout(4000)
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on(
        "response",
        lambda r: errors.append((r.status, r.url)) if r.status >= 400 else None,
    )
    return p


def sign_in(p, user, password):
    visit(p, "/login/")
    p.fill("[name=username]", user)
    p.fill("[name=password]", password)
    p.click(".auth form button")
    p.wait_for_url("**/menu/")


with sync_playwright() as pw:
    b = pw.chromium.launch(
        executable_path=os.getenv("CHROMIUM_PATH"), args=["--no-proxy-server"]
    )
    staff = register_browser(b, 1366)
    sign_in(staff, os.environ["STAFF_USER"], os.environ["STAFF_PASSWORD"])
    for width in [1366, 390, 320]:
        print("Checking", width)
        mobile = width < 600
        customer = register_browser(b, width)

        def snap(name):
            if width == 320:
                if customer.evaluate("document.documentElement.scrollWidth") > width:
                    errors.append((name, width))
            else:
                inspect(customer, name, mobile)

        visit(customer, "/")
        snap("home")
        customer.click(".hero a")
        snap("menu")
        assert customer.locator(".dish").count() == 12
        customer.fill("[name=q]", "couscous")
        customer.click(".search button")
        assert customer.locator(".dish").count() == 1
        customer.click(".picture")
        snap("dish")
        customer.click(".detail button")
        customer.click("button[aria-label^=Increase]")
        assert "92.00 PLN" in customer.inner_text("body")
        snap("cart")
        customer.click('a[href="/checkout/"]')
        snap("login")
        customer.click('a[href="/register/"]')
        snap("register")
        name = "guest" + uuid4().hex[:6]
        password = uuid4().hex
        customer.fill("[name=username]", name)
        for key in ["password1", "password2"]:
            customer.fill("[name=" + key + "]", password)
        customer.click(".auth button")
        customer.wait_for_url("**/checkout/")
        customer.select_option("[name=table]", index=1)
        customer.fill("[name=notes]", "Harissa on the side, please.")
        snap("checkout")
        customer.click("#checkout button")
        customer.wait_for_url("**/orders/")
        assert "Pending" in customer.inner_text("body")
        staff.set_viewport_size(dict(width=width, height=900))
        visit(staff, "/kitchen/")
        ticket = staff.locator("article").filter(has_text=name)
        ticket.locator("button[value=approve]").click()
        ticket.locator("button[value=PREPARING]").click()
        if width == 1366:
            customer.get_by_text("Preparing", exact=True).evaluate(
                "e => e.scrollIntoView()"
            )
            customer.wait_for_selector(
                '[aria-current=step]:text("Preparing")', timeout=16000
            )
        else:
            customer.reload()
        assert "Preparing" in customer.inner_text("[aria-current=step]")
        snap("orders")
        if width != 320:
            inspect(staff, "kitchen", mobile)
        ticket.locator("button[value=READY]").click()
        ticket.locator("button[value=COMPLETED]").click()
        customer.reload()
        assert "Served" in customer.inner_text("[aria-current=step]")
        visit(customer, "/menu/")
        customer.locator(".add").last.click()
        for outcome in ["demo_fail", "demo_success"]:
            visit(customer, "/checkout/")
            customer.check("[value=ONLINE]")
            customer.select_option("[name=outcome]", outcome)
            customer.click("#checkout button")
            customer.wait_for_url("**/orders/")
            assert (
                "Failed" if outcome == "demo_fail" else "Approved"
            ) in customer.locator(".payment").first.inner_text()
        customer.click("button.text")
        sign_in(customer, name, password)
        visit(customer, "/orders/")
        assert customer.locator("article").count() == 3
        customer.close()
    assert not errors, errors
    print("Browser flows passed.")
