"""Изоляция пользователей и шаги в отчёте pytest-html."""

from contextlib import contextmanager
from html import escape

import pytest
import pytest_html
from playwright.sync_api import Page

from tests.shop import Account, login, register


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    return {**browser_context_args, "locale": "en-US"}


@pytest.fixture
def page(context, base_url) -> Page:
    context.add_cookies(
        [
            {"name": name, "value": "dismiss", "url": base_url}
            for name in ("welcomebanner_status", "cookieconsent_status")
        ]
    )
    return context.new_page()


@pytest.fixture
def step(request, page):
    @contextmanager
    def record(title: str):
        page.context.tracing.group(title)
        try:
            yield
        except Exception:
            request.node.user_properties.append(("step", f"Ошибка — {title}"))
            raise
        else:
            request.node.user_properties.append(("step", f"Пройдено — {title}"))
        finally:
            page.context.tracing.group_end()

    return record


@pytest.fixture
def account() -> Account:
    return Account()


@pytest.fixture
def registered(page: Page, account: Account, step) -> Account:
    with step("Зарегистрировать отдельного покупателя"):
        register(page, account)
    return account


@pytest.fixture
def signed_in(page: Page, registered: Account, step) -> Account:
    with step("Войти под зарегистрированным пользователем"):
        login(page, registered)
    return registered


def pytest_html_report_title(report):
    report.title = "Практическая работа 7 — аккаунт Juice Shop"


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    case = item.get_closest_marker("case")
    if not case:
        return report
    report.case_title = " · ".join(case.args)
    if report.when == "call" or report.failed:
        steps = [escape(text) for key, text in report.user_properties if key == "step"]
        extras = getattr(report, "extras", [])
        if steps:
            extras.append(
                pytest_html.extras.html("<ol>" + "".join(f"<li>{s}</li>" for s in steps) + "</ol>")
            )
        report.extras = extras
    return report


def pytest_html_results_table_row(report, cells):
    if title := getattr(report, "case_title", None):
        cells[1] = f'<td class="col-testId">{escape(title)}</td>'
