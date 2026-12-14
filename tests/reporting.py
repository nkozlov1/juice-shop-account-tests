"""Дерево фаз pytest, шагов и вызовов синхронного Playwright для HTML-отчёта."""

import linecache
import re
import sys
import warnings
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter

import pytest
from playwright import sync_api as pw

TESTS = Path(__file__).resolve().parent
ACTIONS = {
    "launch": "Запустить браузер",
    "new_context": "Создать контекст",
    "add_cookies": "Установить cookie",
    "new_page": "Открыть вкладку",
    "goto": "Перейти на страницу",
    "reload": "Обновить страницу",
    "click": "Нажать",
    "fill": "Заполнить поле",
    "press": "Нажать клавишу",
    "set_input_files": "Выбрать файл",
    "set_checked": "Изменить состояние флажка",
    "select_option": "Выбрать значение",
    "get_attribute": "Прочитать атрибут",
    "close": "Закрыть",
    "screenshot": "Сделать скриншот",
    "expect_response": "Начать ожидание ответа",
    "finished": "Дождаться загрузки ответа",
    "set_content": "Задать содержимое страницы",
}


def source(file, line):
    """Только строки из исходников тестов. Аргументы вызова и локальные переменные не читаем."""
    path = Path(file).resolve()
    if not path.is_relative_to(TESTS) or path.suffix != ".py":
        return {}
    lines = []
    for number in range(max(1, line - 1), line + 2):
        text = linecache.getline(str(path), number).rstrip()
        if re.search(r"password|secret|token|answer|\.fill\(|@|\d{12,}", text, re.I):
            text = re.sub(r"""(['"]).*?\1""", '"…"', text)
        lines.append([number, text[:180]])
    return {"file": str(path.relative_to(TESTS)), "line": line, "lines": lines}


class Timeline:
    def __init__(self):
        self.started = perf_counter()
        self.events = []
        self.parents = []
        self.calls = {}

    def begin(self, name, file=None, line=None):
        target = self.parents[-1]["children"] if self.parents else self.events
        event = {"name": name, "children": [], "start": self.now(), "state": "other"}
        if file and line:
            event.update(source(file, line))
        target.append(event)
        return event

    def now(self):
        return round((perf_counter() - self.started) * 1000)

    def finish(self, event, state):
        event.update(ms=self.now() - event["start"], state=state)

    @contextmanager
    def section(self, name, file=None, line=None):
        event = self.begin(name, file, line)
        self.parents.append(event)
        state = "bad"
        try:
            yield event
            state = "ok"
        except pytest.skip.Exception:
            state = "other"
            raise
        finally:
            self.parents.pop()
            self.finish(event, state)

    def entered(self, code, offset):
        frame = sys._getframe(1)
        caller = frame.f_back
        method = code.co_name
        label = "Проверить" if "Assertions" in code.co_qualname else ACTIONS.get(method, "Действие")
        event = self.begin(f"{label} · {code.co_qualname}", caller.f_code.co_filename, caller.f_lineno)
        self.calls[id(frame)] = event

    def returned(self, code, offset, result):
        self.end_call(sys._getframe(1), "ok")

    def unwound(self, code, offset, exception):
        if self.calls:
            self.end_call(sys._getframe(1), "bad")

    def end_call(self, frame, state):
        event = self.calls.pop(id(frame), None)
        if event is not None:
            self.finish(event, state)


def action_codes():
    classes = (
        pw.Page,
        pw.Locator,
        pw.Keyboard,
        pw.BrowserType,
        pw.Browser,
        pw.BrowserContext,
        pw.LocatorAssertions,
        pw.PageAssertions,
        pw.Response,
    )
    for cls in classes:
        for name, func in vars(cls).items():
            if name.startswith(("_", "get_by_")) or name in {"locator", "filter", "nth", "on", "once"}:
                continue
            if hasattr(func, "__code__"):
                yield func.__code__


@contextmanager
def observe_actions(timeline):
    """Отслеживаем вход, возврат и исключение без подмены методов Playwright."""
    monitor = sys.monitoring
    tool = next((i for i in (3, 4) if monitor.get_tool(i) is None), None)
    if tool is None:
        warnings.warn("Недоступен sys.monitoring, HTML покажет только шаги и фикстуры", stacklevel=2)
        yield
        return
    codes = list(action_codes())
    monitor.use_tool_id(tool, "juice-shop-ui")
    events = monitor.events
    try:
        monitor.register_callback(tool, events.PY_START, timeline.entered)
        monitor.register_callback(tool, events.PY_RETURN, timeline.returned)
        monitor.register_callback(tool, events.PY_UNWIND, timeline.unwound)
        # Для PY_UNWIND в Python 3.13 доступна только глобальная подписка.
        monitor.set_events(tool, events.PY_UNWIND)
        for code in codes:
            monitor.set_local_events(tool, code, events.PY_START | events.PY_RETURN)
        yield
    finally:
        monitor.set_events(tool, 0)
        for code in codes:
            monitor.set_local_events(tool, code, 0)
        for event in (events.PY_START, events.PY_RETURN, events.PY_UNWIND):
            monitor.register_callback(tool, event, None)
        monitor.free_tool_id(tool)


CURRENT = pytest.StashKey[Timeline]()


@pytest.hookimpl(wrapper=True)
def pytest_fixture_setup(fixturedef, request):
    timeline = request.config.stash.get(CURRENT, None)
    name = fixturedef.argname
    if timeline is None or name.startswith("_"):
        return (yield)
    code = getattr(fixturedef.func, "__code__", None)
    location = (code.co_filename, code.co_firstlineno) if code else ()
    with timeline.section(f"Фикстура · {name}", *location):
        return (yield)
