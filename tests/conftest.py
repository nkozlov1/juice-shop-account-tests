"""Изоляция пользователей и шаги в отчёте pytest-html."""

import sys
from contextlib import contextmanager
from datetime import datetime
from html import escape
from itertools import count
from pathlib import Path
from time import perf_counter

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
    """Единая нумерация подготовки и действий теста в HTML, JUnit и Trace Viewer."""
    numbers = count(1)
    tracing = page.context.tracing

    @contextmanager
    def group(title, location):
        tracing.group(title, location=location)
        started = perf_counter()
        status = "Ошибка"
        try:
            yield
            status = "Пройдено"
        except pytest.skip.Exception:
            status = "Пропущено"
            raise
        finally:
            ms = round((perf_counter() - started) * 1000)
            source = f"{Path(location['file']).name}:{location['line']}"
            request.node.user_properties.append(("step", f"{title} — {status} — {ms} мс"))
            request.node.stash.setdefault(STEPS, []).append((title, status, ms, source))
            tracing.group_end()

    def record(title: str):
        # Привязываем группу к строке with step(...) в сценарии, а не к contextlib.
        caller = sys._getframe(1)
        location = {"file": caller.f_code.co_filename, "line": caller.f_lineno}
        return group(f"{next(numbers)}. {title}", location)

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


STEPS = pytest.StashKey[list[tuple[str, str, int, str]]]()
START = pytest.StashKey[float]()


def pytest_configure(config):
    config.stash[START] = perf_counter()


def pytest_html_duration_format(duration):
    return f"{round(duration * 1000)} ms"


def pytest_html_report_title(report):
    report.title = "Практическая работа 7 — тестирование аккаунта Juice Shop"


def pytest_html_results_summary(prefix, session):
    template = Path(__file__).with_name("report.html").read_text(encoding="utf-8")
    elapsed = perf_counter() - session.config.stash[START]
    stamp = datetime.now().strftime("%d.%m.%Y, %H:%M:%S")
    seconds = f"{elapsed:.1f}".replace(".", ",")
    prefix.append(template.replace("{{run}}", f"{stamp} · Время прогона {seconds} с"))


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    case = item.get_closest_marker("case")
    if case:
        report.case_title = " · ".join(case.args)
    if report.when == "call" or (report.when == "setup" and not report.passed):
        steps = item.stash.get(STEPS, [])
        if steps:
            rows = "".join(
                f'<li data-ms="{ms}"><span>{escape(title)}</span> '
                f"<small>{escape(source)}</small> <b>{status}</b> <time>{ms} мс</time></li>"
                for title, status, ms, source in steps
            )
            report.extras = [
                *getattr(report, "extras", []),
                pytest_html.extras.html(f'<ul class="steps">{rows}</ul>'),
            ]
    return report


def pytest_html_results_table_row(report, cells):
    if title := getattr(report, "case_title", None):
        cells[1] = f'<td class="col-testId">{escape(title)}</td>'
    file, line, _ = report.location
    source = f"{Path(file).name}:{line + 1}" if line is not None else file
    cells[3] = cells[3].replace("</td>", f' <small class="source">{escape(source)}</small></td>')
