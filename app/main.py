from fastapi import FastAPI, Depends, HTTPException, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy import desc, or_
from datetime import datetime, timedelta
import json

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import models, schemas
from app.database import engine, get_db

# Создаем таблицы
models.Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Чайное гадание Хогвартса",
    description="Салон профессора Трелони - Гадание на чаинках",
    version="1.0.0"
)

# Настройка шаблонов
templates = Jinja2Templates(directory="app/templates")

# Предопределенные значения для фронтенда
HOUSES = ["Гриффиндор", "Слизерин", "Когтевран", "Пуффендуй", "Не распределен"]
TEA_TYPES = ["Эрл Грей", "Ассам", "Дарджилинг", "Улун", "Пуэр", "Лапсанг Сушонг", "Жасминовый"]
CUP_SHAPES = ["Классическая", "Пиала", "С фарфоровым ситечком", "Антикварная", "Магический кристалл"]
SYMBOLS = {
    "Грим": "Смерть (очень плохой знак)",
    "Крест": "Всякие беды и испытания (может быть на дней чашки, предвещая трудности",
    "Сокол": "Смертельный враг (опасность)",
    "Солнце": "Огромна радость (очень хороший знак)",
    "Череп": "Опасность в дороге",
    "Дубинка": "Нападение",
    "Кольцо": "Указывает на брак, обязательства или перемены в семейном статусе",
    "Сердце": "Любовь, страсть, романтические отношения",
    "Змея": "Символ перемен, трансформации или предательства",
    "Дорога/тропинка": "Путешествие, переезды или путь к самопознанию",
    "Луна": "Интуиция, тайны, скрытые желания",

}


# ============ HTML РОУТЫ (ФРОНТЕНД) ============

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request, db: Session = Depends(get_db)):
    """Главная страница - список всех сеансов"""
    sessions = db.query(models.TeaDivinationSession) \
        .order_by(desc(models.TeaDivinationSession.session_date)) \
        .all()

    # Статистика
    total = db.query(models.TeaDivinationSession).count()
    completed = db.query(models.TeaDivinationSession) \
        .filter(models.TeaDivinationSession.is_completed == True) \
        .count()
    upcoming = db.query(models.TeaDivinationSession) \
        .filter(models.TeaDivinationSession.session_date >= datetime.now()) \
        .count()

    return templates.TemplateResponse("index.html", {
        "request": request,
        "sessions": sessions,
        "total": total,
        "completed": completed,
        "upcoming": upcoming,
        "houses": HOUSES,
        "tea_types": TEA_TYPES,
        "cup_shapes": CUP_SHAPES,
        "symbols": SYMBOLS
    })


@app.post("/sessions/create")
async def create_session_form(
        request: Request,
        student_name: str = Form(...),
        student_house: str = Form(...),
        tea_type: str = Form(...),
        cup_shape: str = Form(...),
        session_date: str = Form(...),
        symbols: str = Form(""),
        db: Session = Depends(get_db)
):
    """Создание новой записи через форму"""
    try:
        # Парсим дату
        session_datetime = datetime.fromisoformat(session_date.replace("Z", "+00:00"))

        # Создаем сеанс
        session = models.TeaDivinationSession(
            student_name=student_name,
            student_house=student_house,
            tea_type=tea_type,
            cup_shape=cup_shape,
            session_date=session_datetime,
            appointment_date=datetime.utcnow(),
            symbols_seen=symbols
        )

        db.add(session)
        db.commit()
        db.refresh(session)

        return RedirectResponse(url="/?message=Сеанс создан успешно!", status_code=303)
    except Exception as e:
        return RedirectResponse(url=f"/?error={str(e)}", status_code=303)


@app.get("/sessions/{session_id}/complete")
async def complete_session(session_id: int, db: Session = Depends(get_db)):
    """Отметить сеанс как завершенный"""
    session = db.query(models.TeaDivinationSession) \
        .filter(models.TeaDivinationSession.id == session_id) \
        .first()

    if not session:
        raise HTTPException(status_code=404, detail="Сеанс не найден")

    session.is_completed = True
    session.reading_result = f"Гадание завершено. Увиденные символы: {session.symbols_seen}"
    db.commit()

    return RedirectResponse(url="/?message=Сеанс отмечен как завершенный!", status_code=303)


@app.get("/sessions/{session_id}/pay")
async def mark_paid(session_id: int, db: Session = Depends(get_db)):
    """Отметить оплату"""
    session = db.query(models.TeaDivinationSession) \
        .filter(models.TeaDivinationSession.id == session_id) \
        .first()

    if not session:
        raise HTTPException(status_code=404, detail="Сеанс не найден")

    session.payment_received = True
    db.commit()

    return RedirectResponse(url="/?message=Оплата отмечена!", status_code=303)


@app.get("/sessions/{session_id}/delete")
async def delete_session(session_id: int, db: Session = Depends(get_db)):
    """Удалить сеанс"""
    session = db.query(models.TeaDivinationSession) \
        .filter(models.TeaDivinationSession.id == session_id) \
        .first()

    if not session:
        raise HTTPException(status_code=404, detail="Сеанс не найден")

    db.delete(session)
    db.commit()

    return RedirectResponse(url="/?message=Сеанс удален!", status_code=303)


@app.post("/sessions/{session_id}/reschedule")
async def reschedule_session_form(
        session_id: int,
        request: Request,
        new_date: str = Form(...),
        db: Session = Depends(get_db)
):
    """Перенести сеанс на другую дату"""
    session = db.query(models.TeaDivinationSession) \
        .filter(models.TeaDivinationSession.id == session_id) \
        .first()

    if not session:
        raise HTTPException(status_code=404, detail="Сеанс не найден")

    try:
        new_datetime = datetime.fromisoformat(new_date.replace("Z", "+00:00"))

        if new_datetime < datetime.now():
            return RedirectResponse(url="/?error=Маховик времени - опасная вещь, поэтому новая дата не может быть в прошлом!", status_code=303)

        session.session_date = new_datetime
        db.commit()

        return RedirectResponse(url="/?message=Сеанс перенесен!", status_code=303)
    except Exception as e:
        return RedirectResponse(url=f"/?error={str(e)}", status_code=303)


# ============ API РОУТЫ (JSON) ============

@app.get("/api/sessions", response_model=list[schemas.TeaDivinationResponse])
async def read_sessions(
        skip: int = 0,
        limit: int = 100,
        completed: bool = None,
        house: str = None,
        db: Session = Depends(get_db)
):
    """Получить список всех сеансов (API)"""
    query = db.query(models.TeaDivinationSession)

    if completed is not None:
        query = query.filter(models.TeaDivinationSession.is_completed == completed)

    if house:
        query = query.filter(models.TeaDivinationSession.student_house == house)

    sessions = query.order_by(desc(models.TeaDivinationSession.session_date)) \
        .offset(skip).limit(limit).all()

    return sessions


@app.post("/api/sessions", response_model=schemas.TeaDivinationResponse, status_code=201)
async def create_session(
        session: schemas.TeaDivinationCreate,
        db: Session = Depends(get_db)
):
    """Создать новый сеанс (API)"""
    symbols_json = json.dumps([s.dict() for s in session.symbols_seen]) if session.symbols_seen else None

    db_session = models.TeaDivinationSession(
        student_name=session.student_name,
        student_house=session.student_house,
        tea_type=session.tea_type,
        cup_shape=session.cup_shape,
        session_date=session.session_date,
        appointment_date=datetime.utcnow(),
        symbols_seen=symbols_json
    )

    db.add(db_session)
    db.commit()
    db.refresh(db_session)

    return db_session


@app.put("/api/sessions/{session_id}", response_model=schemas.TeaDivinationResponse)
async def update_session(
        session_id: int,
        session_update: schemas.TeaDivinationUpdate,
        db: Session = Depends(get_db)
):
    """Обновить сеанс (API)"""
    session = db.query(models.TeaDivinationSession) \
        .filter(models.TeaDivinationSession.id == session_id) \
        .first()

    if not session:
        raise HTTPException(status_code=404, detail="Сеанс не найден")

    update_data = session_update.dict(exclude_unset=True)

    if "symbols_seen" in update_data:
        update_data["symbols_seen"] = json.dumps([s.dict() for s in update_data["symbols_seen"]])

    for field, value in update_data.items():
        setattr(session, field, value)

    db.commit()
    db.refresh(session)

    return session


@app.post("/api/sessions/{session_id}/reschedule")
async def reschedule_session(
        session_id: int,
        reschedule: schemas.RescheduleRequest,
        db: Session = Depends(get_db)
):
    """Перенести сеанс на другую дату (API)"""
    session = db.query(models.TeaDivinationSession) \
        .filter(models.TeaDivinationSession.id == session_id) \
        .first()

    if not session:
        raise HTTPException(status_code=404, detail="Сеанс не найден")

    session.session_date = reschedule.new_date
    db.commit()

    return {"message": "Сеанс успешно перенесен", "new_date": reschedule.new_date}


@app.delete("/api/sessions/{session_id}")
async def delete_session_api(session_id: int, db: Session = Depends(get_db)):
    """Удалить сеанс (API)"""
    session = db.query(models.TeaDivinationSession) \
        .filter(models.TeaDivinationSession.id == session_id) \
        .first()

    if not session:
        raise HTTPException(status_code=404, detail="Сеанс не найден")

    db.delete(session)
    db.commit()

    return {"message": "Сеанс успешно удален"}


# Создаем демо-данные при запуске

async def startup_event():
    db = next(get_db())
    try:
        # Проверяем, есть ли уже данные
        if db.query(models.TeaDivinationSession).count() == 0:
            # Создаем демо-сеансы
            demo_sessions = [
                models.TeaDivinationSession(
                    student_name="Гарри Поттер",
                    student_house="Гриффиндор",
                    tea_type="Эрл Грей",
                    cup_shape="Классическая",
                    session_date=datetime.utcnow() + timedelta(days=1),
                    appointment_date=datetime.utcnow(),
                    symbols_seen='[{"symbol": "Грим", "meaning": "Смерть", "position": "Дно"}]',
                    reading_result="Увиден грим - опасный знак, обозначающий смерть, однако не в скором времени "
                ),
                models.TeaDivinationSession(
                    student_name="Драко Малфой",
                    student_house="Слизерин",
                    tea_type="Лапсанг Сушонг",
                    cup_shape="Антикварная",
                    session_date=datetime.utcnow() + timedelta(days=2),
                    appointment_date=datetime.utcnow(),
                    symbols_seen='[{"symbol": "Змея", "meaning": "Трансформация", "position": "Край"}]',
                    is_completed=True,
                    payment_received=True
                ),
                models.TeaDivinationSession(
                    student_name="Гермиона Грейнджер",
                    student_house="Гриффиндор",
                    tea_type="Дарджилинг",
                    cup_shape="С фарфоровым ситечком",
                    session_date=datetime.utcnow() + timedelta(days=3),
                    appointment_date=datetime.utcnow(),
                    symbols_seen='[{"symbol": "Дорога", "meaning": "Путешествие", "position": "Стенка"}]'
                )
            ]

            db.add_all(demo_sessions)
            db.commit()
            print("✅ Демо-данные созданы!")
    finally:
        db.close()


if __name__ == "__main__":
    import uvicorn
    print("=" * 60)
    print("🚀 Запуск сервиса чайного гадания Хогвартса...")
    print("🌐 Откройте в браузере:")
    print("   http://localhost:8000")
    print("   или")
    print("   http://127.0.0.1:8000")
    print("📚 Документация API: http://localhost:8000/docs")
    print("=" * 60)
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)