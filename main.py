"""
To-Do List API
Простое REST API для управления списком задач.
Хранение данных: SQLite (файл todo.db).
"""

import sqlite3
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

DB_PATH = Path(__file__).parent / "todo.db"

app = FastAPI(title="To-Do List API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_connection()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            done INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    conn.commit()
    conn.close()


init_db()


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    done: Optional[bool] = None


class Task(BaseModel):
    id: int
    title: str
    done: bool


@app.get("/tasks", response_model=list[Task])
def get_tasks():
    """Получить список всех задач."""
    conn = get_connection()
    rows = conn.execute("SELECT id, title, done FROM tasks ORDER BY id").fetchall()
    conn.close()
    return [Task(id=r["id"], title=r["title"], done=bool(r["done"])) for r in rows]


@app.get("/tasks/{task_id}", response_model=Task)
def get_task(task_id: int):
    """Получить одну задачу по ID."""
    conn = get_connection()
    row = conn.execute("SELECT id, title, done FROM tasks WHERE id = ?", (task_id,)).fetchone()
    conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    return Task(id=row["id"], title=row["title"], done=bool(row["done"]))


@app.post("/tasks", response_model=Task, status_code=201)
def create_task(task: TaskCreate):
    """Создать новую задачу."""
    title = task.title.strip()
    if not title:
        raise HTTPException(status_code=422, detail="Название задачи не может быть пустым")
    conn = get_connection()
    cursor = conn.execute("INSERT INTO tasks (title, done) VALUES (?, 0)", (title,))
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()
    return Task(id=new_id, title=title, done=False)


@app.put("/tasks/{task_id}", response_model=Task)
def update_task(task_id: int, task: TaskUpdate):
    """Изменить существующую задачу (название и/или статус)."""
    conn = get_connection()
    row = conn.execute("SELECT id, title, done FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if row is None:
        conn.close()
        raise HTTPException(status_code=404, detail="Задача не найдена")

    new_title = row["title"] if task.title is None else task.title.strip()
    if task.title is not None and not new_title:
        conn.close()
        raise HTTPException(status_code=422, detail="Название задачи не может быть пустым")

    new_done = row["done"] if task.done is None else int(task.done)

    conn.execute(
        "UPDATE tasks SET title = ?, done = ? WHERE id = ?",
        (new_title, new_done, task_id),
    )
    conn.commit()
    conn.close()
    return Task(id=task_id, title=new_title, done=bool(new_done))


@app.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int):
    """Удалить задачу по ID."""
    conn = get_connection()
    row = conn.execute("SELECT id FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if row is None:
        conn.close()
        raise HTTPException(status_code=404, detail="Задача не найдена")
    conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()
    return None


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static")
