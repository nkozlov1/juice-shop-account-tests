"""Профиль покупателя и смена пароля в Juice Shop."""

import pytest
from playwright.sync_api import Page, expect

from tests.shop import Account, open_menu_item


def open_profile(page: Page) -> None:
    open_menu_item(page, "Go to user profile")


@pytest.mark.case("P01", "Просмотр профиля покупателя")
def test_p01_profile_details(page: Page, signed_in: Account, step) -> None:
    with step("Открыть профиль покупателя"):
        open_profile(page)
        expect(page.get_by_role("heading", name="User Profile", exact=True)).to_be_visible()

    with step("Сверить почту и роль с данными зарегистрированного покупателя"):
        expect(page.get_by_label("Disabled - Text field for the email")).to_have_value(signed_in.email)
        expect(page.get_by_label("Disabled - Text field for the role")).to_have_value("customer")
