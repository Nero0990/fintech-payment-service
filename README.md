# Fintech Payment Service

Учебный проект в рамках эксплуатационной практики. Микросервис для обработки платежей.

## Стек
- Python 3.11
- FastAPI
- SQLite + SQLAlchemy
- Pydantic

## Функциональность
- Создание платежа с валидацией карты (алгоритм Луна)
- Идемпотентность (защита от дублей)
- Просмотр платежа
- Возврат средств

## Запуск
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload