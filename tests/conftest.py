"""Изоляция пользователей и шаги в отчёте pytest-html."""

import json
import sys
from contextlib import contextmanager, nullcontext
from datetime import datetime
from html import escape
from pathlib import Path
from time import perf_counter

import pytest
import pytest_html
from playwright.sync_api import Page

from scripts.failure_details import describe_failure
from tests import reporting
from tests.reporting import CURRENT, Timeline, observe_actions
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
    numbers = [0]
    timeline = request.config.stash.get(CURRENT, None)
    tracing = page.context.tracing

    @contextmanager
    def group(title, location):
        numbers[-1] += 1
        title = ".".join(map(str, numbers)) + ". " + title
        numbers.append(0)
        tracing.group(title, location=location)
        started = perf_counter()
        status = "Ошибка"
        try:
            with (
                timeline.section(title, location["file"], location["line"])
                if timeline
                else nullcontext()
            ):
                yield
            status = "Пройдено"
        except pytest.skip.Exception:
            status = "Пропущено"
            raise
        finally:
            numbers.pop()
            ms = round((perf_counter() - started) * 1000)
            request.node.user_properties.append(("step", f"{title} — {status} — {ms} мс"))
            tracing.group_end()

    def record(title: str):
        # Привязываем группу к строке with step(...) в сценарии, а не к contextlib.
        caller = sys._getframe(1)
        location = {"file": caller.f_code.co_filename, "line": caller.f_lineno}
        return group(title, location)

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


START = pytest.StashKey[float]()


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_runtest_protocol(item):
    if not item.config.getoption("htmlpath"):
        return (yield)
    timeline = Timeline()
    item.config.stash[CURRENT] = timeline
    try:
        with observe_actions(timeline):
            return (yield)
    finally:
        del item.config.stash[CURRENT]


def phase(item, title):
    timeline = item.config.stash.get(CURRENT, None)
    return timeline.section(title) if timeline else nullcontext()


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_runtest_setup(item):
    with phase(item, "Подготовка"):
        return (yield)


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_runtest_call(item):
    with phase(item, "Выполнение теста"):
        return (yield)


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_runtest_teardown(item):
    with phase(item, "Завершение"):
        return (yield)


def pytest_configure(config):
    config.stash[START] = perf_counter()
    # Сессионные фикстуры создаются вне области tests/conftest.py.
    if not config.pluginmanager.is_registered(reporting):
        config.pluginmanager.register(reporting)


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
    timeline = item.config.stash.get(CURRENT, None)
    if timeline and report.failed and timeline.events and call.excinfo:
        describe_failure(timeline.events[-1], call.excinfo.exconly(), getattr(report, "case_title", ""))
    if timeline and report.when == "teardown":
        tree = escape(json.dumps(timeline.events, ensure_ascii=False))
        report.extras = [
            *getattr(report, "extras", []),
            pytest_html.extras.html(f'<template class="timeline">{tree}</template>'),
        ]
    return report


def pytest_html_results_table_row(report, cells):
    if title := getattr(report, "case_title", None):
        cells[1] = f'<td class="col-testId">{escape(title)}</td>'
    file, line, _ = report.location
    source = f"{Path(file).name}:{line + 1}" if line is not None else file
    cells[3] = cells[3].replace("</td>", f' <small class="source">{escape(source)}</small></td>')
