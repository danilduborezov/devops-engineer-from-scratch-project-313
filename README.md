# Деплой приложения на PaaS (Devops)

[![hexlet-check](https://github.com/danilduborezov/devops-engineer-from-scratch-project-313/actions/workflows/hexlet-check.yml/badge.svg)](https://github.com/danilduborezov/devops-engineer-from-scratch-project-313/actions)
[![CI](https://github.com/danilduborezov/devops-engineer-from-scratch-project-313/actions/workflows/ci.yml/badge.svg)](https://github.com/danilduborezov/devops-engineer-from-scratch-project-313/actions/workflows/ci.yml)

Создайте и задеплойте веб-приложение, подключите базу данных и настройте мониторинг ошибок

Учебный проект Хекслета: https://ru.hexlet.io/programs/devops-engineer-from-scratch


## Стек

- Python 3.12+
- FastAPI и Uvicorn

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

Приложение слушает порт `8080`. В другом терминале отправьте запрос к `/ping`.

```bash
curl http://localhost:8080/ping
```

Ответ — `pong`.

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
