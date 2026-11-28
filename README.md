# Деплой приложения на PaaS (Devops)

[![hexlet-check](https://github.com/danilduborezov/devops-engineer-from-scratch-project-313/actions/workflows/hexlet-check.yml/badge.svg)](https://github.com/danilduborezov/devops-engineer-from-scratch-project-313/actions)
[![CI](https://github.com/danilduborezov/devops-engineer-from-scratch-project-313/actions/workflows/ci.yml/badge.svg)](https://github.com/danilduborezov/devops-engineer-from-scratch-project-313/actions/workflows/ci.yml)

Создайте и задеплойте веб-приложение, подключите базу данных и настройте мониторинг ошибок

Учебный проект Хекслета: https://ru.hexlet.io/programs/devops-engineer-from-scratch


## Стек

- Python 3.12
- FastAPI и Uvicorn
- Sentry SDK

## Установка

Для запуска нужны `uv` и `make`. Клонируйте репозиторий и перейдите в его каталог.

```bash
git clone https://github.com/danilduborezov/devops-engineer-from-scratch-project-313.git
cd devops-engineer-from-scratch-project-313
```

## Использование

Запустите приложение из корня проекта. При первом запуске `uv` создаст виртуальное окружение и установит зависимости.

```bash
make run
```

Приложение слушает порт из переменной `PORT`. По умолчанию используется `8080`. В другом терминале отправьте запрос к `/ping`.

```bash
curl http://localhost:8080/ping
```

Ответ — `pong`.

## Деплой на Render

[Приложение на Render — GET /ping](https://devops-engineer-from-scratch-project-313-yamw.onrender.com/ping)

Подключите репозиторий в Render через **New → Blueprint**. Файл [`render.yaml`](render.yaml) задаёт Web Service с runtime Python, тарифом Free и проверкой состояния через `/ping`. Команда сборки — `uv sync --frozen`, команда запуска — `make run`. Версию Python задаёт переменная `PYTHON_VERSION` в `render.yaml`, порт передаёт Render. [Документация Render](https://render.com/docs/infrastructure-as-code)

При создании сервиса укажите в Render `DATABASE_URL` со строкой подключения к базе и `SENTRY_DSN` из проекта Sentry или Bugsink. После деплоя проверьте `/ping` по HTTPS.

```bash
APP_URL='https://devops-engineer-from-scratch-project-313-yamw.onrender.com'
curl --fail --show-error --silent "$APP_URL/ping"
```

## Мониторинг ошибок в Bugsink

SDK отправляет необработанные ошибки, когда задан `SENTRY_DSN`. [Документация Sentry для FastAPI](https://docs.sentry.io/platforms/python/integrations/fastapi/)

Для проверки временно добавьте в Render переменную `SENTRY_TEST_TOKEN` со случайным значением и дождитесь деплоя. Используйте терминал, где уже задан `APP_URL`. После команды `read` введите то же значение токена и нажмите Enter. Затем отправьте запрос.

```bash
read -rs SENTRY_TEST_TOKEN
curl --silent --show-error --output /dev/null --write-out '%{http_code}\n' \
  --request POST --header "Authorization: Bearer $SENTRY_TEST_TOKEN" \
  "$APP_URL/sentry-debug"
```

Ожидаемый ответ — `500`. В разделе **Issues** должно появиться событие `RuntimeError: Sentry deployment check`. После проверки удалите `SENTRY_TEST_TOKEN` из настроек сервиса.

Bugsink получил два события с `/sentry-debug` на Render и сгруппировал их в задачу `HEXLETPROJECT2-1`.

![Задача HEXLETPROJECT2-1 в Bugsink с двумя событиями RuntimeError](docs/bugsink-event.png)

## Проверки

- `make test` запускает тесты pytest.
- `make lint` проверяет код с помощью Ruff по правилам из `pyproject.toml`.

GitHub Actions выполняет обе команды при отправке изменений в `main` и в pull request.

---

<details>
<summary>Автоматические тесты Хекслета</summary>

Тесты запускаются на каждый коммит. За запуск отвечает файл `.github/workflows/hexlet-check.yml` — не удаляйте и не переименовывайте ни его, ни репозиторий.

</details>

## О Хекслете

[Хекслет](https://ru.hexlet.io/) — школа программирования: авторские программы обучения с практикой, поддержкой наставников и реальными проектами, которые остаются в резюме. Этот репозиторий — один из таких проектов.
