"""
Автоматические тесты для To-Do List API.
Используются в ручном тестировании (тест-кейсы TC-01..TC-05)
и запускаются автоматически в CI/CD (GitHub Actions).
"""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent.parent))

# Используем отдельную тестовую базу данных, чтобы не портить рабочую
TEST_DB = Path(__file__).parent.parent / "test_todo.db"
if TEST_DB.exists():
    TEST_DB.unlink()

import main  # noqa: E402
main.DB_PATH = TEST_DB
main.init_db()

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def clean_db():
    """Очищаем таблицу перед каждым тестом, чтобы тесты не влияли друг на друга."""
    conn = main.get_connection()
    conn.execute("DELETE FROM tasks")
    conn.commit()
    conn.close()
    yield


# ---------- TC-01: позитивный сценарий — добавление задачи ----------

def test_create_task_success():
    response = client.post("/tasks", json={"title": "Купить молоко"})
    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "Купить молоко"
    assert data["done"] is False
    assert isinstance(data["id"], int)


# ---------- TC-02: негативный сценарий — пустое название задачи ----------

def test_create_task_empty_title_rejected():
    response = client.post("/tasks", json={"title": ""})
    assert response.status_code == 422


def test_create_task_whitespace_title_rejected():
    """Строка из пробелов не должна считаться валидным названием."""
    response = client.post("/tasks", json={"title": "   "})
    assert response.status_code == 422


# ---------- TC-03: отметка задачи выполненной ----------

def test_mark_task_done():
    created = client.post("/tasks", json={"title": "Сделать отчёт"}).json()
    response = client.put(f"/tasks/{created['id']}", json={"done": True})
    assert response.status_code == 200
    assert response.json()["done"] is True


# ---------- TC-04: удаление задачи ----------

def test_delete_task():
    created = client.post("/tasks", json={"title": "Временная задача"}).json()
    delete_response = client.delete(f"/tasks/{created['id']}")
    assert delete_response.status_code == 204

    get_response = client.get(f"/tasks/{created['id']}")
    assert get_response.status_code == 404


# ---------- TC-05: граничное значение — максимальная длина названия ----------

def test_create_task_max_length_title():
    """Название ровно 200 символов должно приниматься (граница допустимого диапазона)."""
    title = "A" * 200
    response = client.post("/tasks", json={"title": title})
    assert response.status_code == 201
    assert response.json()["title"] == title


def test_create_task_title_too_long_rejected():
    """Название длиннее 200 символов должно отклоняться (проверка limit+1)."""
    title = "A" * 201
    response = client.post("/tasks", json={"title": title})
    assert response.status_code == 422


# ---------- Дополнительно: обращение к несуществующему идентификатору ----------

def test_get_nonexistent_task_returns_404():
    response = client.get("/tasks/999999")
    assert response.status_code == 404


def test_update_nonexistent_task_returns_404():
    response = client.put("/tasks/999999", json={"done": True})
    assert response.status_code == 404


def test_delete_nonexistent_task_returns_404():
    response = client.delete("/tasks/999999")
    assert response.status_code == 404
