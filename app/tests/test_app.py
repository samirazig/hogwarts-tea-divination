import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app, models
from app.database import Base, get_db
import tempfile
import os
from datetime import datetime, timedelta

# Создаем временную БД для тестов
TEST_DB_PATH = tempfile.mktemp(suffix='.db')
TEST_DATABASE_URL = f"sqlite:///{TEST_DB_PATH}"

engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

import time  # Добавьте эту строку в начале файла


@pytest.fixture(scope="function")
def db():
    """Создаем чистую БД для каждого теста"""
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

        engine.dispose()

        # Небольшая пауза для Windows(так как без этого выдавало ошибку)
        time.sleep(0.05)

        # Теперь безопасно удаляем файл
        if os.path.exists(TEST_DB_PATH):
            try:
                os.remove(TEST_DB_PATH)
            except PermissionError:
                # Если все еще ошибка, пропускаем удаление
                print(f"Не удалось удалить {TEST_DB_PATH}, файл все еще занят")


@pytest.fixture(scope="function")
def client(db):
    """Тестовый клиент FastAPI"""

    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_read_root(client):
    """Тест главной страницы"""
    response = client.get("/")
    assert response.status_code == 200
    assert "чайное гадание хогвартса" in response.text.lower()


def test_create_session_api(client):
    """Тест создания сеанса через API"""
    future_date = (datetime.now() + timedelta(days=1)).isoformat()

    session_data = {
        "student_name": "Тестовый клиент",
        "student_house": "Гриффиндор",
        "tea_type": "Эрл Грей",
        "cup_shape": "Классическая",
        "session_date": future_date,
        "symbols_seen": [
            {"symbol": "Солнце", "meaning": "Радость", "position": "Дно"}
        ]
    }

    response = client.post("/api/sessions", json=session_data)
    assert response.status_code == 201
    data = response.json()
    assert data["student_name"] == "Тестовый клиент"
    assert data["tea_type"] == "Эрл Грей"
    assert "id" in data


def test_get_sessions_api(client):
    """Тест получения списка сеансов"""
    response = client.get("/api/sessions")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_update_session_api(client):
    """Тест обновления сеанса"""
    # Сначала создаем сеанс
    future_date = (datetime.now() + timedelta(days=1)).isoformat()
    create_response = client.post("/api/sessions", json={
        "student_name": "Обновляемый",
        "tea_type": "Тестовый",
        "session_date": future_date
    })
    session_id = create_response.json()["id"]

    # Обновляем
    update_data = {"is_completed": True, "reading_result": "Тест завершен"}
    response = client.put(f"/api/sessions/{session_id}", json=update_data)

    assert response.status_code == 200
    data = response.json()
    assert data["is_completed"] == True
    assert data["reading_result"] == "Тест завершен"


def test_delete_session_api(client):
    """Тест удаления сеанса"""
    # Создаем сеанс
    future_date = (datetime.now() + timedelta(days=1)).isoformat()
    create_response = client.post("/api/sessions", json={
        "student_name": "Для удаления",
        "student_house": "Гриффиндор",
        "tea_type": "Тестовый",
        "cup_shape": "Классическая",
        "session_date": future_date
    })

    # Проверяем, что создание прошло успешно
    assert create_response.status_code == 201
    session_id = create_response.json()["id"]

    # Удаляем
    delete_response = client.delete(f"/api/sessions/{session_id}")
    assert delete_response.status_code == 200
    assert delete_response.json()["message"] == "Сеанс успешно удален"


    all_sessions_response = client.get("/api/sessions")
    assert all_sessions_response.status_code == 200

    # Ищем ID удаленного сеанса в списке всех сеансов
    all_sessions = all_sessions_response.json()
    remaining_ids = [session["id"] for session in all_sessions]
    assert session_id not in remaining_ids, f"Сеанс {session_id} все еще существует!"


def test_reschedule_session_api(client):
    """Тест переноса сеанса"""
    # Создаем сеанс
    future_date = (datetime.now() + timedelta(days=1)).isoformat()
    create_response = client.post("/api/sessions", json={
        "student_name": "Для переноса",
        "tea_type": "Тестовый",
        "session_date": future_date
    })
    session_id = create_response.json()["id"]

    # Переносим
    new_date = (datetime.now() + timedelta(days=2)).isoformat()
    reschedule_data = {"new_date": new_date}
    response = client.post(f"/api/sessions/{session_id}/reschedule", json=reschedule_data)

    assert response.status_code == 200
    assert response.json()["message"] == "Сеанс успешно перенесен"