# UI-тесты аккаунта Juice Shop

Для проверки аккаунта в Juice Shop выбрали [19 сценариев](docs/test-cases.md). Тесты на Python и Playwright добавляются по мере слияния PR.

## Первая установка

Понадобятся Git и контейнерный движок для Juice Shop. Для тестов выберите окружение Nix или системный Python 3.13. В первом терминале скачайте проект.

```bash
git clone https://github.com/nkozlov1/juice-shop-account-tests.git
cd juice-shop-account-tests
```

### NixOS и Linux с Nix

На Linux x86_64 и aarch64 flake предоставляет Python 3.13 и системные библиотеки для Chromium. Включите возможности Nix `nix-command` и `flakes`. Для запуска окружения нужны пользовательские пространства имён Linux, которые использует Bubblewrap.

```bash
nix run .
python3.13 -m venv .venv-nix
source .venv-nix/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium
```

Chromium устанавливается в `.venv-nix`. После обновления Playwright повторите установку Chromium. Для повторной работы выполните `nix run .` и снова активируйте `.venv-nix`. Запустите магазин во втором терминале по инструкции ниже. Если на NixOS настроен Podman, в команде запуска магазина можно заменить `docker` на `podman`. После установки переходите к проверке списка тестов.

Если direnv уже подключён к вашей оболочке, один раз выполните `direnv allow` в корне проекта. При входе в каталог direnv добавит команду `juice-shop-tests`, которая открывает то же окружение, что и `nix run .`. На машине без Nix `.envrc` оставит системное окружение доступным для установки ниже.

### Установка через системный Python

Создайте и активируйте виртуальное окружение. Выберите команды для своей системы.

**macOS и Linux**

```bash
python3.13 -m venv .venv
source .venv/bin/activate
```

**Windows PowerShell**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Установите зависимости и Chromium. На Linux при нехватке системных библиотек используйте `python -m playwright install --with-deps chromium`.

```bash
python -m pip install -r requirements.txt
python -m playwright install chromium
```

### Проверка списка тестов

Проверьте, какие тесты есть в скачанной версии. Эта команда выводит список кейсов и сохраняет предыдущий отчёт.

```bash
python -m pytest -o "addopts=" --collect-only -q
```

В полной версии последняя строка начинается с `19 tests collected`. Если видите `no tests collected` и код выхода `5`, проверьте наличие файлов `tests/test_*.py` в выбранной ветке. После слияния кейсов обновите локальную `main` командой `git pull --ff-only`.

## Запуск магазина и тестов

**Во втором терминале** запустите Juice Shop. Дождитесь, пока [откроется каталог](http://127.0.0.1:3000), и оставьте терминал открытым.

```bash
docker run --rm -p 127.0.0.1:3000:3000 bkimminich/juice-shop:v20.4.0
```

**В первом терминале** из корня проекта запустите регистрацию. В окне Chromium будет видно, как Playwright заполняет форму, входит в новый аккаунт и проверяет почту в меню. Параметр `--slowmo 300` замедляет действия на 300 мс.

```bash
python -m pytest -k a01 --headed --slowmo 300
```

Для полного прогона выполните следующую команду и откройте `reports/index.html` в браузере.

```bash
python -m pytest -n 4
```

### Другие режимы

| Что проверить | Команда |
| --- | --- |
| Все тесты по очереди без окна | `python -m pytest` |
| Все тесты по очереди с окном | `python -m pytest --headed --slowmo 300` |
| Один сценарий покупки с окном | `python -m pytest -k o03 --headed --slowmo 300` |
| Повторить падения из кеша pytest | `python -m pytest --lf --lfnf=none` |
| Повторить только заявку на вывоз | `python -m pytest -k o04` |
| Сохранить трассу даже успешной регистрации | `python -m pytest -k a01 --tracing on` |

Для отдельной группы передайте путь к файлу, например `python -m pytest tests/test_authorization.py`. Для выбора по коду возьмите идентификатор из [таблицы сценариев](docs/test-cases.md). Если порт 3000 занят, при запуске Docker укажите `-p 127.0.0.1:3001:3000`, а к команде pytest добавьте `--base-url http://127.0.0.1:3001`.

## Три прогона с отдельными отчётами

Обычный запуск перезаписывает отчёт. Для сравнения трёх прогонов скопируйте блок для своего терминала целиком. Оставьте магазин запущенным. В каждом прогоне тесты создадут новых покупателей.

**macOS и Linux — Bash или Zsh**

```bash
series="reports/series-$(date +%Y%m%d-%H%M%S)"
for i in 1 2 3; do
  dir="$series/run-$i"
  python -m pytest -n 4 --html="$dir/index.html" --junitxml="$dir/results.xml" --output="$dir/artifacts"
done
```

**Windows PowerShell**

```powershell
$series = "reports/series-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
foreach ($i in 1..3) {
    $dir = "$series/run-$i"
    python -m pytest -n 4 --html="$dir/index.html" --junitxml="$dir/results.xml" --output="$dir/artifacts"
}
```

В `reports/series-…/` появятся папки `run-1`, `run-2` и `run-3`. Откройте в каждой `index.html` и сравните коды упавших тестов и шаги. Чтобы изменить число повторов, поменяйте список `1 2 3` в Bash/Zsh или диапазон `1..3` в PowerShell.

## Как разобрать результат

В HTML-отчёте нажмите на строку теста, чтобы увидеть шаги на русском. При падении найдите шаг «Ошибка», сравните ожидаемый и фактический результат и откройте скриншот. Файл `results.xml` содержит результаты в формате JUnit.

**Известное падение O04.** На Juice Shop v20.4.0 магазин принимает заявку на вывоз 150 л, но показывает сообщение об отправке коробки. Если из 19 сценариев упадёт только O04, ожидаемый итог полного прогона — `18 passed, 1 failed` и код выхода `1`. Проверьте, что упал именно O04 на шаге подтверждения. [Подробности дефекта](docs/test-cases.md#что-известно-о-падении-o04)

Для пошагового разбора найдите `trace.zip` в `test-results/` после обычного запуска или в `artifacts/` нужного прогона. Выполните команду, подставив путь к архиву.

```bash
python -m playwright show-trace "путь/к/trace.zip"
```

После проверки остановите контейнер сочетанием Ctrl+C во втором терминале. При следующем запуске Docker создаст чистый магазин. Для повторной работы откройте папку проекта и снова активируйте своё виртуальное окружение по инструкции установки.

## Проверки перед PR

```bash
python -m pip check
python -m ruff check .
python -m ruff format --check .
```

В [GitHub Actions](https://github.com/nkozlov1/juice-shop-account-tests/actions) выберите запуск для нужного коммита. После прогона UI в разделе **Artifacts** доступен архив для каждого набора. Распакуйте его целиком и откройте `reports/index.html`. [Распределение работы и ревью](docs/team.md)
