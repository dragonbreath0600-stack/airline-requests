# Система приёма и обработки заявок пассажиров авиакомпании

Пассажир подаёт заявку на рейс, оператор её одобряет, система резервирует места и отправляет уведомление.

## Сервисы
- gateway — единая точка входа (порт 8080)
- flights-service — рейсы и свободные места
- requests-service — заявки пассажиров (статусы NEW, APPROVED, REJECTED)
- notifications-service — уведомления (пишет в лог)
- db — PostgreSQL 16, volume db_data

## Технологии
Python 3.12, FastAPI, PostgreSQL 16, Docker, Docker Compose

## Схема
Client -> Gateway -> Flights / Requests / Notifications -> PostgreSQL

Подробнее: docs/architecture.drawio, docs/architecture.png

## Запуск
```
docker compose up --build -d
docker compose ps
bash docs/curl-examples.sh
```
