# Деплой приложения на PaaS (Devops)

[![hexlet-check](https://github.com/danilduborezov/devops-engineer-from-scratch-project-313/actions/workflows/hexlet-check.yml/badge.svg)](https://github.com/danilduborezov/devops-engineer-from-scratch-project-313/actions)
[![CI](https://github.com/danilduborezov/devops-engineer-from-scratch-project-313/actions/workflows/ci.yml/badge.svg)](https://github.com/danilduborezov/devops-engineer-from-scratch-project-313/actions/workflows/ci.yml)

Создайте и задеплойте веб-приложение, подключите базу данных и настройте мониторинг ошибок

Учебный проект Хекслета: https://ru.hexlet.io/programs/devops-engineer-from-scratch


## Стек

- Python 3.12
- FastAPI и Uvicorn
- PostgreSQL и SQLModel
- Sentry SDK

Код, тесты и конфигурация Python находятся в `backend/`. Модели ссылок
описаны в `backend/models.py`, маршруты API — в `backend/links.py`.

## Установка

Для запуска нужны `uv` и `make`. Клонируйте репозиторий и перейдите в его каталог.

```bash
git clone https://github.com/danilduborezov/devops-engineer-from-scratch-project-313.git
cd devops-engineer-from-scratch-project-313
```

## Использование

Создайте локальную базу PostgreSQL и задайте `DATABASE_URL` в окружении или в файле `.env` в корне проекта. Подставьте параметры своей базы. При запуске приложение автоматически создаст таблицу ссылок.

```bash
DATABASE_URL='postgres://postgres:password@localhost:5432/appdb' make run
```

Приложение слушает порт из переменной `PORT`. По умолчанию используется `8080`. В другом терминале отправьте запрос к `/ping`.

```bash
curl http://localhost:8080/ping
```

Ответ — `pong`.

## Локальный интерфейс

Установите Node.js 20.19+ в ветке 20 или Node.js 22.12 и новее. В терминале,
где вы запускаете `make dev`, команды `node --version` и `npm --version`
должны вывести версии. Если Node.js уже установлен, добавьте каталог с
`node` и `npm` в `PATH` этого терминала. С тем же `DATABASE_URL` установите
зависимости и запустите оба процесса.

```bash
npm ci
make dev
```

Откройте http://localhost:5173/. В панели Network запросы интерфейса к
`/api/links` идут на порт `5173`. Vite передаёт их на
`API_URL`, по умолчанию `http://localhost:8080`.

Для отдельной проверки CORS выполните в консоли этой страницы прямой запрос
на порт `8080`. Браузер должен вывести список ссылок и заголовок пагинации.

```javascript
const response = await fetch("http://localhost:8080/api/links");
console.log(await response.json(), response.headers.get("Content-Range"));
```

## API коротких ссылок

После запуска документация доступна по адресу `http://localhost:8080/docs`.

| Метод и путь | Успешный ответ |
| --- | --- |
| `GET /api/links` | `200` со списком ссылок |
| `POST /api/links` | `201` с созданной ссылкой |
| `GET /api/links/{id}` | `200` со ссылкой |
| `PUT /api/links/{id}` | `200` с обновлённой ссылкой |
| `DELETE /api/links/{id}` | `204` без тела |
| `GET /r/{short_name}` | `302` с исходным URL в заголовке `Location` |

Для пагинации передайте `range` как JSON-массив `[начало, конец]`. Отсчёт начинается с нуля, правая граница исключена. `GET /api/links?range=[5,10]` пропустит первые пять записей и вернёт до пяти следующих в порядке `id`. При 42 ссылках заголовок будет `Content-Range: links 5-10/42`. Если запрошенная страница выходит за конец списка, заголовок отражает фактически возвращённый диапазон. Для пустой выборки заголовок имеет формат `Content-Range: links */N`, где `N` — общее число ссылок. Без `range` возвращается весь список. Некорректный диапазон даёт `422`.

Для POST и PUT передайте `original_url` и `short_name`. Имя должно быть уникальным и может содержать латинские буквы, цифры, дефисы и подчёркивания. При совпадении имени API возвращает `409`, при отсутствии записи — `404`, при ошибке валидации — `422`. В ответах с ошибками подробности находятся в поле `detail`.

Базовый адрес для `short_url` задаёт `BASE_URL`. Если переменная не задана, приложение использует адрес запроса.

## Запуск приложения со встроенным UI

С настроенным `DATABASE_URL` выполните `make build` и `make run`. Сборка устанавливает зависимости Python и npm и копирует собранный фронтенд в `public/`. Откройте `http://localhost:8080/` и проверьте создание, просмотр, редактирование и удаление ссылки. Из браузера запросы к `/api/links` идут по тому же адресу, что и страница. Запрос к `/ping` возвращает `pong`, а короткая ссылка перенаправляет на исходный URL.

## Деплой на Render

[Приложение на Render](https://devops-engineer-from-scratch-project-313-yamw.onrender.com/)

Подключите репозиторий в Render через **New → Blueprint**. Файл [`render.yaml`](render.yaml) задаёт Web Service с runtime Python, тарифом Free и проверкой состояния через `/ping`. Команда сборки устанавливает `uv` и выполняет `make build`. Команда запуска — `make run`. Версию Python задаёт `PYTHON_VERSION`, порт передаёт Render. Blueprint заполняет `BASE_URL` публичным HTTPS-адресом сервиса из `RENDER_EXTERNAL_URL`. [Документация Render](https://render.com/docs/infrastructure-as-code)

При синхронизации Blueprint привязывает PostgreSQL на тарифе Free и передаёт её внутренний адрес сервису через `DATABASE_URL`. Укажите в Render `SENTRY_DSN` из проекта Sentry или Bugsink. После деплоя откройте UI по публичному адресу и повторите проверку ссылок. В ответах API `short_url` должен начинаться с публичного HTTPS-адреса приложения. [Документация Render Postgres](https://render.com/docs/postgresql-creating-connecting)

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

- `make test` запускает тесты pytest на PostgreSQL.
- `make lint` проверяет код с помощью Ruff по правилам из `backend/pyproject.toml`.

Для локального запуска создайте отдельную базу PostgreSQL и передайте её адрес через `TEST_DATABASE_URL`. Пользователю базы нужно право создавать схемы. Тесты создают и удаляют собственную схему для каждого теста.

```bash
TEST_DATABASE_URL='postgres://postgres:password@localhost:5432/links_test' make test
```

GitHub Actions запускает тесты на PostgreSQL 18 и выполняет Ruff при отправке изменений в `main` и в pull request.

---

<details>
<summary>Автоматические тесты Хекслета</summary>

Тесты запускаются на каждый коммит. За запуск отвечает файл `.github/workflows/hexlet-check.yml` — не удаляйте и не переименовывайте ни его, ни репозиторий.

</details>

## О Хекслете

[Хекслет](https://ru.hexlet.io/) — школа программирования: авторские программы обучения с практикой, поддержкой наставников и реальными проектами, которые остаются в резюме. Этот репозиторий — один из таких проектов.
