"""Профиль покупателя и смена пароля в Juice Shop."""

from base64 import b64decode
from dataclasses import replace

import pytest
from playwright.sync_api import Page, expect

from tests.shop import Account, check_email, login, logout, open_menu_item, open_privacy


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

    with step(
        "Сверить почту и роль с данными зарегистрированного покупателя",
        expected="В профиле указаны почта текущего покупателя и роль customer",
    ):
        expect(page.get_by_label("Disabled - Text field for the email")).to_have_value(signed_in.email)
        expect(page.get_by_label("Disabled - Text field for the role")).to_have_value("customer")


@pytest.mark.case("P02", "Сохранение имени после обновления профиля")
def test_p02_save_username(page: Page, signed_in: Account, step) -> None:
    name = "TeaLover"
    with step("Открыть профиль и сохранить новое имя"):
        open_profile(page)
        save_username(page, name)

    with step(
        "Обновить страницу и сверить имя под аватаром и в поле ввода",
        expected="После обновления новое имя видно под аватаром и в поле имени",
    ):
        check_saved_name(page, name)


@pytest.mark.case("P03", "Сохранение загруженного аватара")
def test_p03_upload_avatar(page: Page, signed_in: Account, step) -> None:
    png = b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGNg1Y0HAADMAJLhyRL/AAAAAElFTkSuQmCC"
    )
    with step("Открыть профиль и запомнить исходный аватар"):
        open_profile(page)
        avatar = page.get_by_role("img", name="profile picture", exact=True)
        initial_src = avatar.get_attribute("src")
        assert initial_src, "У исходного аватара нет пути"

    with step("Загрузить PNG размером 1 × 1 и проверить смену аватара"):
        page.get_by_label("Input for selecting the profile picture").set_input_files(
            {"name": "avatar.png", "mimeType": "image/png", "buffer": png}
        )
        page.get_by_role("button", name="Button to upload the profile picture").click()
        expect(avatar).not_to_have_attribute("src", initial_src)
        saved_src = avatar.get_attribute("src")
        assert saved_src, "После загрузки нет пути к аватару"

    with step(
        "Обновить профиль и проверить путь и исходную ширину изображения",
        expected="Виден загруженный аватар с исходной шириной 1 пиксель",
    ):
        page.reload()
        expect(avatar).to_have_attribute("src", saved_src)
        expect(avatar).to_be_visible()
        expect(avatar).to_have_js_property("naturalWidth", 1)


@pytest.mark.case("P04", "Повторная смена имени в одном профиле")
def test_p04_replace_username(page: Page, signed_in: Account, step) -> None:
    first_name, second_name = "AppleFan", "MangoFan"
    with step("Сохранить первое имя и проверить его после обновления"):
        open_profile(page)
        save_username(page, first_name)
        check_saved_name(page, first_name)

    with step("Заменить первое имя вторым"):
        save_username(page, second_name)

    with step(
        "Обновить профиль и убедиться, что осталось только второе имя",
        expected="Под аватаром и в поле имени отображается только последнее имя",
    ):
        check_saved_name(page, second_name)
        expect(page.get_by_role("article").get_by_text(first_name, exact=True)).to_have_count(0)


def submit_password_change(page: Page, *, current: str, new: str) -> None:
    open_privacy(page, "Go to change password page")
    page.get_by_label("Field to enter the current password").fill(current)
    page.get_by_label("Field for the new password").fill(new)
    page.get_by_label("Field to repeat the new password").fill(new)
    page.get_by_role("button", name="Button to confirm the change").click()


@pytest.mark.case("S01", "Вход с новым паролем после смены пароля")
def test_s01_change_password(page: Page, signed_in: Account, step) -> None:
    updated = replace(signed_in, password="Updated!2026")
    with step("Указать текущий пароль и дважды ввести новый пароль"):
        submit_password_change(page, current=signed_in.password, new=updated.password)

    with step("Проверить подтверждение смены пароля", expected="Магазин подтвердил смену пароля"):
        expect(page.get_by_role("status")).to_have_text("Your password was successfully changed.")

    with step("Выйти и войти с новым паролем"):
        logout(page)
        login(page, updated)

    with step("Сверить почту в меню с исходной почтой покупателя"):
        check_email(page, signed_in)


@pytest.mark.case("S04", "Отказ в смене пароля при неверном текущем пароле")
def test_s04_incorrect_current_password(page: Page, signed_in: Account, step) -> None:
    with step("Указать неверный текущий пароль и два одинаковых новых значения"):
        submit_password_change(page, current="Incorrect!2026", new="Updated!2026")

    with step("Проверить ошибку текущего пароля", expected="Магазин сообщил о неверном текущем пароле"):
        expect(page.get_by_role("alert")).to_have_text("Current password is not correct.")

    with step("Выйти и проверить, что исходный пароль продолжает действовать"):
        logout(page)
        login(page, signed_in)
        check_email(page, signed_in)
