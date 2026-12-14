import re

import pytest
from playwright.sync_api import Page, expect

from tests.shop import check_email, login, logout, open_account, open_menu_item, register


def check_guest_menu(page: Page) -> None:
    open_account(page)
    sign_in = page.get_by_role("menuitem", name="Go to login page")
    profile = page.get_by_role("menuitem", name="Go to user profile")
    sign_out = page.get_by_role("menuitem", name="Logout")
    expect(sign_in, "Гостю должен быть доступен вход").to_be_visible()
    expect(sign_in).to_be_enabled()
    expect(profile, "После выхода профиль должен исчезнуть из меню").to_be_hidden()
    expect(sign_out, "После выхода пункт выхода должен исчезнуть").to_be_hidden()
    page.keyboard.press("Escape")


@pytest.mark.case("A01", "Регистрация нового покупателя")
def test_a01_registration(page, account, step):
    with step("Заполнить форму регистрации и перейти на страницу входа"):
        register(page, account)
    with step("Проверить уведомление об успешной регистрации"):
        confirmation = page.locator("mat-snack-bar-container").filter(
            has_text="Registration completed successfully. You can now log in."
        )
        expect(confirmation, "Магазин должен подтвердить создание аккаунта").to_be_visible()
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
    with step("Проверить меню гостя сразу после выхода"):
        check_guest_menu(page)
    with step("Обновить страницу и убедиться, что сеанс не восстановился"):
        page.reload(wait_until="domcontentloaded")
        check_guest_menu(page)


@pytest.mark.case("A03", "Включение и отключение «Запомнить меня» после повторного входа")
def test_a03_remember_me(page, registered, step):
    remember = page.get_by_role("checkbox", name="Checkbox to stay logged in or not logged in")
    password = page.get_by_label("Text field for the login password")
    with step("Проверить начальное состояние флажка в новом контексте"):
        expect(remember, "До первого входа флажок должен быть снят").not_to_be_checked()
    with step("Войти с включённым флажком «Запомнить меня»"):
        login(page, registered, remember=True)
    with step("Выйти и повторно открыть форму входа"):
        logout(page)
        open_menu_item(page, "Go to login page")
    with step("Проверить, что флажок отмечен, а поле пароля пустое"):
        expect(remember, "При повторном открытии формы флажок должен быть отмечен").to_be_checked()
        expect(password, "При выходе поле пароля должно очищаться").to_have_value("")
    with step("Войти в тот же аккаунт со снятым флажком"):
        login(page, registered, remember=False)
    with step("Выйти и проверить, что форма запомнила отключение"):
        logout(page)
        open_menu_item(page, "Go to login page")
        expect(remember, "После отключения флажок должен остаться снятым").not_to_be_checked()
        expect(password).to_have_value("")


@pytest.mark.case("A04", "Сессия сохраняется после обновления страницы")
def test_a04_session_after_reload(page, signed_in, step):
    with step("Проверить почту активного аккаунта до обновления"):
        check_email(page, signed_in)
    with step("Обновить каталог и проверить почту в меню"):
        page.reload(wait_until="domcontentloaded")
        check_email(page, signed_in)
    with step("Открыть профиль из меню без повторного входа"):
        open_menu_item(page, "Go to user profile")
        expect(page, "Профиль должен открыться без повторного входа").to_have_url(
            re.compile(r"/profile$")
        )
    with step("Сверить почту в профиле с исходным аккаунтом"):
        email = page.get_by_label("Disabled - Text field for the email")
        expect(email, "Почта должна совпадать с адресом до обновления").to_have_value(signed_in.email)
