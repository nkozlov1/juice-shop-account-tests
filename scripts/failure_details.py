import re

CHECKS = {
    "to_be_visible": ("Элемент виден", "Элемент не стал видимым"),
    "to_be_hidden": ("Элемент скрыт", "Элемент остался видимым"),
    "to_be_enabled": ("Элемент доступен", "Элемент недоступен"),
    "to_be_disabled": ("Элемент недоступен", "Элемент остался доступен"),
    "to_be_checked": ("Вариант выбран", "Вариант не выбран"),
    "not_to_be_checked": ("Выбор снят", "Вариант остался выбран"),
    "to_have_url": ("Открыта нужная страница", "Адрес страницы отличается"),
    "to_have_value": ("В поле нужное значение", "Значение поля отличается"),
    "to_have_text": ("Текст совпадает с ожидаемым", "Элемент содержит другой текст"),
    "to_contain_text": ("Элемент содержит нужный текст", "Текст не найден в элементе"),
    "to_have_count": ("Найдено нужное число элементов", "Число элементов отличается"),
    "to_have_attribute": ("Атрибут имеет нужное значение", "Атрибут отсутствует или отличается"),
    "not_to_have_attribute": ("Значение атрибута изменилось", "Сохранилось прежнее значение"),
    "to_have_js_property": ("Свойство имеет нужное значение", "Значение свойства отличается"),
}

ACTIONS = {
    "click": "Удалось нажать на элемент",
    "fill": "Поле заполнено",
    "goto": "Страница открылась",
    "reload": "Страница обновилась",
    "launch": "Браузер запущен",
    "Подготовка": "Данные и окружение готовы к запуску",
    "Выполнение теста": "Сценарий выполнен без ошибок",
    "Завершение": "Ресурсы освобождены без ошибок",
}

ERRORS = {
    "Executable doesn't exist": "Исполняемый файл браузера не найден",
    "strict mode violation": "Локатор нашёл несколько элементов",
    "element(s) not found": "Элемент не найден",
    "TimeoutError": "Истекло время ожидания",
    "JSONDecodeError": "Не удалось прочитать JSON",
    "net::ERR_CONNECTION_REFUSED": "Не удалось подключиться к приложению",
}


def comparison(name, error, title):
    if "Ожидалось: 'Thank you for using our convenient recycling service. We will pick up" in error:
        volume = re.search(r"\b([0-9]{1,4}) л(?:итров)?\b", title)
        amount = f" {volume[1]} л" if volume else ""
        expected = f"Подтверждение вывоза{amount} на выбранную дату"
        if (
            "получено: 'Thank you for using our eco-friendly recycling self-service. "
            "We will send you a pomace recycling box asap.';" in error
        ):
            return expected, "Магазин подтвердил отправку коробки"
        if "получено: '<уведомление не появилось>';" in error:
            return expected, "Уведомление не появилось"

    method = name.rsplit(".", 1)[-1]
    if method == "to_have_count":
        count = re.search(
            r"expected to have count '([0-9]{1,5})'\s*(?:E\s+)?Actual value: ([0-9]{1,5})\b", error
        )
        if count:
            return f"Количество элементов - {count[1]}", f"Количество элементов - {count[2]}"
    expected = ACTIONS.get(method, re.sub(r"^\d+(?:\.\d+)*\. ", "", name))
    actual = "Шаг завершился с ошибкой. Подробности в диагностике pytest"
    if method in CHECKS:
        expected, mismatch = CHECKS[method]
        if "AssertionError" in error:
            actual = mismatch
    elif "AssertionError" in error:
        actual = "Проверка не прошла. Подробности в диагностике pytest"

    for marker, reason in ERRORS.items():
        if marker in error:
            return expected, reason
    return expected, actual


def describe_failure(phase, error, title):
    step = phase
    while failed := [child for child in step["children"] if child["state"] == "bad"]:
        step = failed[-1]
    step["expected"], step["actual"] = comparison(step["name"], error, title)
