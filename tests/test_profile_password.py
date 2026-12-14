"""Профиль покупателя и смена пароля в Juice Shop."""

import pytest
from playwright.sync_api import Page, expect

from tests.shop import Account, open_menu_item


def open_profile(page: Page) -> None:
    open_menu_item(page, "Go to user profile")


def save_username(page: Page, name: str) -> None:
    page.get_by_label("Text field for the username").fill(name)
    page.get_by_role("button", name="Button to save/set the username").click()
    expect(page.get_by_role("article").get_by_text(name, exact=True)).to_be_visible()


def check_saved_name(page: Page, name: str) -> None:
    page.reload()
    expect(page.get_by_role("article").get_by_text(name, exact=True)).to_be_visible()
    expect(page.get_by_label("Text field for the username")).to_have_value(name)


@pytest.mark.case("P01", "Просмотр профиля покупателя")
def test_p01_profile_details(page: Page, signed_in: Account, step) -> None:
    with step("Открыть профиль покупателя"):
        open_profile(page)
        expect(page.get_by_role("heading", name="User Profile", exact=True)).to_be_visible()

    with step("Сверить почту и роль с данными зарегистрированного покупателя"):
        expect(page.get_by_label("Disabled - Text field for the email")).to_have_value(signed_in.email)
        expect(page.get_by_label("Disabled - Text field for the role")).to_have_value("customer")


@pytest.mark.case("P02", "Сохранение имени после обновления профиля")
def test_p02_save_username(page: Page, signed_in: Account, step) -> None:
    name = "TeaLover"
    with step("Открыть профиль и сохранить новое имя"):
        open_profile(page)
        save_username(page, name)

    with step("Обновить страницу и сверить имя под аватаром и в поле ввода"):
        check_saved_name(page, name)


@pytest.mark.case("P04", "Повторная смена имени в одном профиле")
def test_p04_replace_username(page: Page, signed_in: Account, step) -> None:
    first_name, second_name = "AppleFan", "MangoFan"
    with step("Сохранить первое имя и проверить его после обновления"):
        open_profile(page)
        save_username(page, first_name)
        check_saved_name(page, first_name)

    with step("Заменить первое имя вторым"):
        save_username(page, second_name)

    with step("Обновить профиль и убедиться, что осталось только второе имя"):
        check_saved_name(page, second_name)
        expect(page.get_by_role("article").get_by_text(first_name, exact=True)).to_have_count(0)
