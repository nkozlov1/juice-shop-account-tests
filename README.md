# Практическая работа 7. Аккаунт Juice Shop

Команда проверяет 17 сценариев в Chromium на Python 3.13, pytest и Playwright. В [таблице сценариев](docs/test-cases.md) собраны предусловия и ожидания. В [порядке работы](docs/team.md) указаны ветки, файлы и пары для ревью.

## Первый запуск

Установите Python 3.13, Git и Docker. Для доступа к приватному репозиторию примите приглашение.

```bash
git clone https://github.com/nkozlov1/juice-shop-account-tests.git
cd juice-shop-account-tests
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium
```

В Windows PowerShell создайте окружение через `py -3.13 -m venv .venv` и активируйте его через `.venv\Scripts\Activate.ps1`. На Linux для установки системных библиотек используйте `python -m playwright install --with-deps chromium`.

В отдельном терминале запустите магазин. Дождитесь открытия [каталога](http://127.0.0.1:3000). После работы остановите контейнер сочетанием Ctrl+C. При новом запуске контейнера создаётся чистая база.

```bash
docker run --rm -p 127.0.0.1:3000:3000 bkimminich/juice-shop:v20.4.0
```

## Как прогнать тесты

В начальной ветке есть общая настройка и фикстуры. Кейсы добавляются в четырёх PR. До появления первого файла с тестами pytest сообщает об отсутствии тестов и возвращает код 5.

```bash
python -m pytest --collect-only -q
python -m pytest -n 4
```

Для запуска с окном браузера используйте `python -m pytest --headed --slowmo 300`. Один сценарий можно выбрать по коду, например `python -m pytest -k o04`. Для магазина на другом локальном порту добавьте `--base-url http://127.0.0.1:3001`.

| Участник | Запуск своего набора |
| --- | --- |
| 1 | `python -m pytest tests/test_authorization.py` |
| 2 | `python -m pytest tests/test_profile_password.py` |
| 3 | `python -m pytest tests/test_security_privacy.py` |
| 4 | `python -m pytest tests/test_orders_payment.py` |

## Как читать отчёт

Откройте `reports/index.html` в браузере и разверните строку нужного теста. Внутри показаны шаги, для падения добавлены сообщение проверки и снимок. Результаты JUnit лежат в `reports/results.xml`. Трассы сохраняются в подкаталогах `test-results/`. Откройте нужную командой `python -m playwright show-trace путь/к/trace.zip`. Новый запуск перезаписывает результаты.

В полном наборе на v20.4.0 известен дефект O04. Пользователь запрашивает вывоз 150 л, а магазин подтверждает отправку коробки. При воспроизведении ожидается 16 успешных тестов и одно падение. Команда pytest возвращает код 1. Подробности приведены в [описании O04](docs/test-cases.md#что-известно-о-падении-o04).

## Проверки перед PR

```bash
python -m pip check
python -m ruff check .
python -m ruff format --check .
python -m pytest -n 4
```

В GitHub Actions откройте запуск CI для нужного коммита и скачайте артефакт с отчётом из раздела Artifacts. В описании PR укажите фактическое число кейсов в ветке и результат проверки.
