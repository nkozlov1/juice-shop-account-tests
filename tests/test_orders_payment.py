"""UI-проверки заказов и оплаты."""

import re
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import pytest
from playwright.sync_api import Locator, Page, TimeoutError, expect

from tests.shop import login, logout, open_menu_item

APPLE_JUICE = "Apple Juice (1000ml)"
CARD_NUMBER = "4242424242424242"
CARD_LAST_DIGITS = CARD_NUMBER[-4:]
ORDERS_MENU = "Show Orders and Payment Menu"


def save_address(page: Page) -> str:
    street = f"{uuid4().hex[:8]} Orchard Lane"
    open_menu_item(page, "Go to saved address page", ORDERS_MENU)
    page.get_by_role("button", name="Add New Address", exact=True).click()
    fields = {
        "Name": "Test Customer",
        "Country": "United States",
        "Mobile Number": "2025550108",
        "ZIP Code": "20001",
        "Address": street,
        "City": "Washington",
        "State": "DC",
    }
    for label, value in fields.items():
        page.get_by_label(label, exact=True).fill(value)
    page.get_by_role("button", name="Submit").click()
    expect(page.get_by_role("row").filter(has_text=street)).to_be_visible()
    return street


def save_card(page: Page) -> None:
    open_menu_item(page, "Go to saved payment methods page", ORDERS_MENU)
    page.get_by_role("button", name=re.compile(r"^Add new card")).click()
    page.get_by_label("Name", exact=True).fill("Test Customer")
    page.get_by_label("Card Number", exact=True).fill(CARD_NUMBER)
    page.get_by_label("Expiry Month", exact=True).select_option("12")
    page.get_by_label("Expiry Year", exact=True).select_option(index=0)
    page.get_by_role("button", name="Submit").click()
    expect(card_row(page)).to_be_visible()


def card_row(page: Page) -> Locator:
    number_cell = page.get_by_role("cell", name=re.compile(rf"{CARD_LAST_DIGITS}$"))
    return page.get_by_role("row").filter(has=number_cell)


def start_checkout(page: Page) -> None:
    page.get_by_role("button", name="Back to homepage").click()
    product = page.locator("app-product").filter(has=page.get_by_text(APPLE_JUICE, exact=True))
    product.get_by_role("button", name="Add to Basket").click()
    expect(page.get_by_text(f"Placed {APPLE_JUICE} into basket.", exact=True)).to_be_visible()
    page.get_by_role("button", name="Show the shopping cart").click()
    expect(page.get_by_text(APPLE_JUICE, exact=True)).to_be_visible()
    page.get_by_role("button", name=re.compile(r"Checkout$")).click()


def choose_address_and_delivery(page: Page, street: str) -> None:
    address = page.get_by_role("row").filter(has_text=street)
    address.get_by_text(street, exact=False).click()
    expect(address.get_by_role("radio")).to_be_checked()
    page.get_by_role("button", name="Continue", exact=True).click()

    expect(page.get_by_text(street, exact=False)).to_be_visible()
    standard = page.get_by_text("Standard Delivery", exact=True)
    delivery = page.get_by_role("row").filter(has=standard)
    standard.click()
    expect(delivery.get_by_role("radio")).to_be_checked()
    page.get_by_role("button", name="Proceed to delivery method selection").click()


def select_card(page: Page) -> None:
    card = card_row(page).get_by_role("radio")
    card.click()
    expect(card).to_be_checked()
    page.get_by_role("button", name="Proceed to review").click()


@pytest.mark.case("O01", "Сохранённые адрес и карта при оформлении")
def test_o01_saved_address_and_card(page: Page, signed_in, step):
    with step("Сохранить адрес и тестовую карту"):
        street = save_address(page)
        save_card(page)

    with step("Выйти и снова войти в тот же аккаунт"):
        logout(page)
        login(page, signed_in)

    with step("Добавить яблочный сок в корзину и начать оформление"):
        start_checkout(page)

    with step("Выбрать сохранённый адрес, стандартную доставку и карту с нужными последними цифрами"):
        choose_address_and_delivery(page, street)
        select_card(page)

    with step(
        "Проверить адрес и карту на странице проверки заказа",
        expected="В заказе видны сохранённый адрес и последние цифры выбранной карты",
    ):
        expect(page.get_by_text("Order Summary", exact=True)).to_be_visible()
        expect(page.get_by_text(street, exact=False)).to_be_visible()
        expect(page.get_by_text(re.compile(rf"Card ending in.*{CARD_LAST_DIGITS}$"))).to_be_visible()


@pytest.mark.case("O02", "Пополнение кошелька тестовой картой")
def test_o02_wallet_top_up(page: Page, signed_in, step):
    amount = Decimal("20")
    balance = page.locator("app-wallet .confirmation")
    with step("Сохранить тестовую карту"):
        save_card(page)

    with step("Открыть кошелёк и записать начальный баланс"):
        open_menu_item(page, "Go to wallet page", ORDERS_MENU)
        expect(balance, "Кошелёк должен показать загруженный баланс").to_have_text(
            re.compile(r"^\s*-?\d+\.\d{2}\s*$")
        )
        initial_balance = Decimal(balance.inner_text())

    with step("Внести 20 и выбрать сохранённую тестовую карту"):
        page.get_by_label("Enter an amount").fill(str(amount))
        page.get_by_role("button", name="Button to continue to payment").click()
        select_card(page)

    with step(
        "После возврата в кошелёк проверить увеличение баланса ровно на 20",
        expected="Открыт кошелёк, баланс увеличился на сумму пополнения",
    ):
        expect(page).to_have_url(re.compile(r"#/wallet$"))
        expected_balance = initial_balance + amount
        expect(balance, f"Начальный баланс: {initial_balance}; внесено: {amount}").to_have_text(
            f"{expected_balance:.2f}"
        )


@pytest.mark.case("O03", "Оплаченный заказ в истории покупок")
def test_o03_order_history(page: Page, signed_in, step):
    with step("Сохранить адрес и тестовую карту"):
        street = save_address(page)
        save_card(page)

    with step("Добавить яблочный сок, выбрать адрес, стандартную доставку и карту"):
        start_checkout(page)
        choose_address_and_delivery(page, street)
        select_card(page)

    with step("Оплатить заказ и сохранить номер из ссылки в подтверждении"):
        page.get_by_role("button", name="Complete your purchase").click()
        expect(page.get_by_role("heading", name="Thank you for your purchase!")).to_be_visible()
        track_order = page.get_by_role("link", name="Track Orders", exact=True)
        expect(track_order).to_have_attribute("href", re.compile(r"[?&]id=[^&]+"))
        href = track_order.get_attribute("href")
        # У hash-маршрута Angular параметры находятся после символа #.
        order_id = parse_qs(urlsplit(urlsplit(href).fragment).query)["id"][0]

    with step(
        "Найти в истории тот же заказ и проверить товар внутри него",
        expected="В истории есть заказ с тем же номером и выбранным товаром",
    ):
        open_menu_item(page, "Go to order history page", ORDERS_MENU)
        order_number = page.get_by_text(f"#{order_id}", exact=True)
        order = page.locator("app-order-history .table-container").filter(has=order_number)
        expect(order_number, f"В истории должен быть заказ #{order_id}").to_be_visible()
        expect(order.get_by_role("cell", name=APPLE_JUICE, exact=True)).to_be_visible()


def describe_pickup_failure(status: int, notification: str | None) -> str:
    if status != 201:
        return f"При отправке заявки магазин вернул HTTP {status} вместо 201"
    if not notification:
        return "Уведомление не появилось"
    if notification == (
        "Thank you for using our eco-friendly recycling self-service. "
        "We will send you a pomace recycling box asap."
    ):
        return "Магазин подтвердил отправку коробки"
    return "Уведомление не подтверждает вывоз на выбранную дату"


@pytest.mark.case("O04", "Заявка на вывоз 150 литров на выбранную дату")
def test_o04_recycling_pickup(page: Page, signed_in, step):
    quantity = 150
    with step("Сохранить адрес для вывоза"):
        street = save_address(page)

    with step(f"Заполнить заявку на {quantity} л, выбрать адрес, вывоз и дату через неделю"):
        open_menu_item(page, "Go to recycling page", ORDERS_MENU)
        pickup_date = date.today() + timedelta(days=7)
        input_date = f"{pickup_date.month}/{pickup_date.day}/{pickup_date.year}"
        page.get_by_label("Quantity", exact=True).fill(str(quantity))
        address = page.get_by_role("row").filter(has_text=street)
        address.get_by_text(street, exact=False).click()
        expect(address.get_by_role("radio")).to_be_checked()
        pickup = page.get_by_role("checkbox", name=re.compile(r"^Please pickup"))
        pickup.check()
        date_input = page.get_by_label("Pickup Date", exact=True)
        date_input.fill(input_date)
        date_input.press("Tab")
        expect(date_input).to_have_value(input_date)

    with step("Отправить заявку и дождаться ответа POST /api/Recycles/"):
        with page.expect_response(
            lambda response: (
                urlsplit(response.url).path == "/api/Recycles/" and response.request.method == "POST"
            )
        ) as submitted:
            page.get_by_role("button", name="Submit", exact=True).click()
        response = submitted.value

    with step(
        "Проверить создание заявки и подтверждение вывоза на выбранную дату",
        expected=f"Подтверждение вывоза {quantity} л на выбранную дату",
    ) as result:
        sent_pickup = response.request.post_data_json.get("isPickUp")
        returned_pickup = response.json().get("data", {}).get("isPickup") if response.ok else None
        prefix = "Thank you for using our convenient recycling service. We will pick up your pomace on "
        notification = page.locator("mat-snack-bar-container [matsnackbarlabel]")
        try:
            actual = notification.inner_text(timeout=5_000).strip()
        except TimeoutError:
            actual = None
        # Магазин может показать дату в формате поля либо сериализовать местную полночь в UTC.
        pickup_utc = datetime.combine(pickup_date, time.min).astimezone(timezone.utc)
        expected_dates = (
            input_date,
            pickup_date.isoformat(),
            pickup_utc.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        )
        expected = tuple(f"{prefix}{value}." for value in expected_dates)
        evidence = (
            f"Ожидалось: {expected[0]!r}; получено: {actual!r}; дата: {pickup_date}; "
            f"HTTP: {response.status}; isPickUp в запросе: {sent_pickup!r}; "
            f"isPickup в ответе: {returned_pickup!r}"
        )
        confirmed = response.status == 201 and actual in expected
        if not confirmed:
            result.actual = describe_pickup_failure(response.status, actual)
        assert confirmed, evidence
