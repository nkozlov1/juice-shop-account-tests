import json
import os
import re
from datetime import datetime, timezone
from html import escape, unescape
from pathlib import Path


def public_step(step):
    result = {key: step[key] for key in ("name", "state", "ms", "start")}
    if "file" in step:
        result.update(file=step["file"], line=step["line"])
    result["children"] = [public_step(child) for child in step["children"]]
    return result


def add_pickup_details(call, log):
    message = unescape(log)
    if (
        "Ожидалось: 'Thank you for using our convenient recycling service. We will pick up"
        not in message
    ):
        return
    if (
        "получено: 'Thank you for using our eco-friendly recycling self-service. "
        "We will send you a pomace recycling box asap.';" in message
    ):
        actual = "Магазин подтвердил отправку коробки"
    elif "получено: '<уведомление не появилось>';" in message:
        actual = "Уведомление не появилось"
    else:
        return
    failed = next((step for step in reversed(call["children"]) if step["state"] == "bad"), None)
    if failed:
        failed.update(expected="Подтверждение вывоза 150 л на выбранную дату", actual=actual)


def read_suite(path, suite):
    exit_code = path.with_name("exit-code.txt").read_text(encoding="utf-8").strip()
    if exit_code not in {"0", "1"}:
        raise ValueError(f"{suite} завершился с кодом pytest {exit_code}, отчёт не публикуется")
    html = path.read_text(encoding="utf-8")
    match = re.search(r'data-jsonblob="([^"]+)"', html)
    if not match:
        raise ValueError(f"Не найдены результаты pytest-html в {path}")
    tests = json.loads(unescape(match[1]))["tests"]
    if not tests or not all(tests.values()):
        raise ValueError(f"Нет результатов тестов в {path}")

    executed = False
    for rows in tests.values():
        first = rows[0]
        title = unescape(first["testId"])
        if not re.match(r"^[APSDO]\d+ · ", title):
            raise ValueError(f"Сценарий без маркера case или ошибка сбора в {path}")
        timeline = next(
            (
                extra["content"]
                for extra in first["extras"]
                if extra["format_type"] == "html"
                and extra["content"].startswith('<template class="timeline">')
            ),
            None,
        )
        if not timeline:
            raise ValueError(f"Не найдены шаги сценария в {path}")
        steps = json.loads(unescape(timeline.split(">", 1)[1].removesuffix("</template>")))
        if not steps:
            raise ValueError(f"Пустой список шагов в {path}")
        phases = [{"result": row["result"], "duration": row["duration"]} for row in rows]
        events = [public_step(step) for step in steps]
        call = next((event for event in events if event["name"] == "Выполнение теста"), None)
        if call:
            executed = True
            if title.startswith("O04 · ") and first["result"] == "Failed" and call["state"] == "bad":
                add_pickup_details(call, first.get("log", ""))
        phases[0].update(title=title, source=f"{suite}.py", events=events)
        yield phases

    if not executed:
        raise ValueError(f"{suite} — ни один тест не дошёл до выполнения, отчёт не публикуется")


def build():
    tests = {}
    suites = json.loads(os.environ["SUITES"])
    for suite in suites:
        directory = Path("artifacts") / f"{suite}-report"
        if len(suites) == 1 and not directory.exists():
            directory = Path("artifacts")
        path = directory / "reports" / "index.html"
        if not path.exists():
            path = directory / "index.html"
        for phases in read_suite(path, suite):
            tests[str(len(tests))] = phases
    if not tests:
        raise ValueError("Нет результатов для публикации")

    repo = f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}"
    data = {
        "title": "Практическая работа 7 — тестирование аккаунта Juice Shop",
        "runUrl": f"{repo}/actions/runs/{os.environ['GITHUB_RUN_ID']}",
        "tests": tests,
    }
    stamp = datetime.now(timezone.utc).strftime("%d.%m.%Y, %H:%M UTC")
    label = f"{stamp} · {os.environ['GITHUB_REF_NAME']} · {os.environ['GITHUB_SHA'][:7]}"
    template = Path("tests/report.html").read_text(encoding="utf-8")
    payload = escape(json.dumps(data, ensure_ascii=False))
    page = (
        '<!doctype html><html lang="ru"><head><meta charset="utf-8">'
        f"<title>{data['title']}</title></head><body>"
        f'<div id="data-container" hidden data-jsonblob="{payload}"></div>'
        + template.replace("{{run}}", escape(label))
        + "</body></html>"
    )
    output = Path(os.environ.get("PAGES_DIR", "site")) / "index.html"
    output.parent.mkdir(exist_ok=True)
    output.write_text(page, encoding="utf-8")
    print(f"Сценариев в отчёте — {len(tests)}")


if __name__ == "__main__":
    build()
