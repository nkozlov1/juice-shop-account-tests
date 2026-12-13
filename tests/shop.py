"""Общие действия в интерфейсе Juice Shop."""

import re
from dataclasses import dataclass, field
from uuid import uuid4

from playwright.sync_api import Page, expect


@dataclass(frozen=True)
class Account:
    email: str = field(default_factory=lambda: f"workshop-{uuid4().hex}@example.test")
    password: str = "Workshop!2026"
    question: str = "Your favorite book?"
    answer: str = "An Orchard for Testing"


def open_account(page: Page) -> None:
    page.get_by_role("button", name="Show/hide account menu").click()


def open_menu_item(page: Page, name: str, submenu: str | None = None) -> None:
    open_account(page)
    if submenu:
        page.get_by_role("menuitem", name=submenu).click()
    page.get_by_role("menuitem", name=name, exact=True).click()


def open_privacy(page: Page, item: str) -> None:
    open_menu_item(page, item, "Show Privacy and Security Menu")


def register(page: Page, account: Account) -> None:
    page.goto("/#/login", wait_until="domcontentloaded")
    with page.expect_response("**/api/SecurityQuestions/") as questions:
        page.get_by_role("link", name="Not yet a customer?").click()
    assert questions.value.ok, "Не загрузились контрольные вопросы"
    questions.value.finished()
    page.get_by_label("Email address field").fill(account.email)
    page.get_by_label("Field for the password").fill(account.password)
    page.get_by_label("Field to confirm the password").fill(account.password)
    page.get_by_role("combobox", name="Selection list for the security question").click()
    page.get_by_role("option", name=account.question, exact=True).click()
    page.get_by_label("Field for the answer to the security question").fill(account.answer)
    page.get_by_role("button", name="Button to complete the registration").click()
    expect(page, "После регистрации должна открыться страница входа").to_have_url(
        re.compile(r"#/login$")
    )
    expect(page.get_by_role("button", name="Login", exact=True)).to_be_visible()


def login(page: Page, account: Account, *, remember: bool = False) -> None:
    page.goto("/#/login", wait_until="domcontentloaded")
    page.get_by_label("Text field for the login email").fill(account.email)
    page.get_by_label("Text field for the login password").fill(account.password)
    page.get_by_role("checkbox", name="Checkbox to stay logged in or not logged in").set_checked(
        remember
    )
    page.get_by_role("button", name="Login", exact=True).click()
    expect(page, "После входа должен открыться каталог").to_have_url(re.compile(r"#/search$"))


def logout(page: Page) -> None:
    open_menu_item(page, "Logout")


def check_email(page: Page, account: Account) -> None:
    open_account(page)
    profile = page.get_by_role("menuitem", name="Go to user profile")
    expect(profile, "В меню должна быть почта текущего пользователя").to_contain_text(account.email)
    page.keyboard.press("Escape")
