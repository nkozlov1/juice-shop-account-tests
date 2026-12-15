import json
import re
from dataclasses import replace

import pytest
from playwright.sync_api import expect

from tests.shop import check_email, login, open_account, open_privacy

NEW_PASSWORD = "Workshop!New2026"


@pytest.mark.case("S02", "Восстановление пароля по контрольному вопросу")
def test_s02_password_reset(page, registered, step):
    answer = page.get_by_label("Field for the answer to the security question")
    with step("Открыть восстановление пароля и проверить контрольный вопрос"):
        page.get_by_role("link", name="Forgot your password?").click()
        page.get_by_label("Email address field").fill(registered.email)
        expect(answer).to_have_attribute("placeholder", registered.question)

    with step("Ответить на контрольный вопрос и задать новый пароль"):
        answer.fill(registered.answer)
        page.get_by_label("Field for New Password", exact=True).fill(NEW_PASSWORD)
        page.get_by_label("Field to confirm the new password").fill(NEW_PASSWORD)
        page.get_by_role("button", name="Button to confirm the changes").click()
        expect(page.get_by_text("Your password was successfully changed.", exact=True)).to_be_visible()

    with step("Войти с новым паролем и сверить почту в меню аккаунта"):
        login(page, replace(registered, password=NEW_PASSWORD))
        check_email(page, registered)


@pytest.mark.case("S03", "Блокировка смены пароля при несовпадении")
def test_s03_password_mismatch(page, signed_in, step):
    confirmation = page.get_by_label("Field to repeat the new password")
    mismatch = page.get_by_text("Passwords do not match", exact=True)
    submit = page.get_by_role("button", name="Button to confirm the change")

    with step("Открыть смену пароля и ввести несовпадающие значения"):
        open_privacy(page, "Go to change password page")
        page.get_by_label("Field to enter the current password").fill(signed_in.password)
        page.get_by_label("Field for the new password").fill(NEW_PASSWORD)
        confirmation.fill("Workshop!Other2026")
        confirmation.press("Tab")

    with step("Проверить ошибку несовпадения и заблокированную кнопку"):
        expect(mismatch).to_be_visible()
        expect(submit).to_be_disabled()

    with step("Исправить подтверждение и проверить, что форма снова доступна"):
        confirmation.fill(NEW_PASSWORD)
        confirmation.press("Tab")
        expect(mismatch).to_be_hidden()
        expect(submit).to_be_enabled()


@pytest.mark.case("D01", "Просмотр политики конфиденциальности")
def test_d01_privacy_policy(page, signed_in, step):
    with step("Открыть политику конфиденциальности из меню аккаунта"):
        open_privacy(page, "Go to privacy policy page")

    with step("Проверить заголовок и раздел о сборе и использовании данных"):
        expect(page.get_by_role("heading", name="Privacy Policy", exact=True)).to_be_visible()
        collection = page.get_by_role("heading", name="A. Information Collection And Use", exact=True)
        expect(collection).to_be_visible()


@pytest.mark.case("D02", "Экспорт персональных данных в JSON")
def test_d02_data_export(page, signed_in, step):
    with step("Выбрать JSON и открыть первый экспорт в новой вкладке"):
        open_privacy(page, "Go to data export page")
        page.get_by_role("radio", name="Export Option JSON").click()
        with page.expect_popup() as popup:
            page.get_by_role("button", name="Button to send the request").click()

    with step("Разобрать JSON и сверить почту экспортированного аккаунта"):
        body = popup.value.locator("body")
        expect(body).to_contain_text(re.compile(r"\S"))
        exported = json.loads(body.inner_text())
        assert isinstance(exported, dict), "Экспорт должен содержать объект JSON"
        assert exported.get("email") == signed_in.email, "В экспорте должна быть почта аккаунта"


@pytest.mark.case("D03", "Запрос на удаление персональных данных")
def test_d03_data_erasure(page, signed_in, step):
    with step("Открыть форму удаления и подтвердить почту и ответ"):
        open_privacy(page, "Go to data subject page")
        page.get_by_label("Confirm Email Address").fill(signed_in.email)
        page.get_by_label("Answer", exact=True).fill(signed_in.answer)

    with step("Отправить запрос и проверить подтверждение"):
        page.get_by_role("button", name="Delete User Data").click()
        confirmation = "Sorry to see you leave! Your erasure request will be processed shortly."
        expect(page.get_by_text(confirmation, exact=True)).to_be_visible()

    with step("Вернуться в магазин и убедиться, что сеанс завершён"):
        page.get_by_role("link", name="Go To HomePage").click()
        expect(page.get_by_text("All Products", exact=True)).to_be_visible()
        open_account(page)
        expect(page.get_by_role("menuitem", name="Go to login page")).to_be_visible()
        expect(page.get_by_role("menuitem", name="Go to user profile")).to_be_hidden()
