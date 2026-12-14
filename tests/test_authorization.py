import re

import pytest
from playwright.sync_api import expect

from tests.shop import check_email, login, logout, open_account, open_menu_item, register


@pytest.mark.case("A01", "Регистрация нового покупателя")
def test_a01_registration(page, account, step):
    with step("Заполнить форму регистрации и перейти на страницу входа"):
        register(page, account)
    with step("Войти с данными нового покупателя"):
        login(page, account)
    with step("Проверить почту нового покупателя в меню"):
        check_email(page, account)


@pytest.mark.case("A02", "Вход и выход из аккаунта")
def test_a02_login_logout(page, registered, step):
    with step("Войти и проверить почту в меню аккаунта"):
        login(page, registered)
        check_email(page, registered)
    with step("Выйти из аккаунта"):
        logout(page)
    with step("Проверить, что в меню снова доступен вход"):
        open_account(page)
        sign_in = page.get_by_role("menuitem", name="Go to login page")
        expect(sign_in, "После выхода в меню должен появиться пункт входа").to_be_visible()


@pytest.mark.case("A03", "Флажок «Запомнить меня» сохраняется после выхода")
def test_a03_remember_me(page, registered, step):
    remember = page.get_by_role("checkbox", name="Checkbox to stay logged in or not logged in")
    with step("Проверить начальное состояние флажка в новом контексте"):
        expect(remember, "До первого входа флажок должен быть снят").not_to_be_checked()
    with step("Войти с включённым флажком «Запомнить меня»"):
        login(page, registered, remember=True)
    with step("Выйти и повторно открыть форму входа"):
        logout(page)
        open_menu_item(page, "Go to login page")
    with step("Проверить, что флажок остался отмеченным"):
        expect(remember, "При повторном открытии формы флажок должен быть отмечен").to_be_checked()


@pytest.mark.case("A04", "Сессия сохраняется после обновления страницы")
def test_a04_session_after_reload(page, signed_in, step):
    with step("Обновить каталог и открыть профиль"):
        page.reload(wait_until="domcontentloaded")
        open_menu_item(page, "Go to user profile")
    with step("Проверить, что сохранился вход в тот же аккаунт"):
        expect(page, "Профиль должен открыться без повторного входа").to_have_url(
            re.compile(r"/profile$")
        )
        email = page.get_by_label("Disabled - Text field for the email")
        expect(email, "Почта должна совпадать с адресом до обновления").to_have_value(signed_in.email)
