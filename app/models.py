from sqlalchemy import Column, Integer, String, DateTime, Text, Boolean
from sqlalchemy.sql import func
from .database import Base
from datetime import datetime


class TeaDivinationSession(Base):
    """Модель сеанса гадания"""
    __tablename__ = "divination_sessions"

    id = Column(Integer, primary_key=True, index=True)

    # Информация о студенте
    student_name = Column(String(100), nullable=False)
    student_house = Column(String(50), default="Не распределен")  # Гриффиндор, Слизерин и т.д.

    # Детали сеанса
    tea_type = Column(String(50), nullable=False)  # Вид чая
    cup_shape = Column(String(50))  # Форма чашки
    reading_result = Column(Text)  # Результат гадания

    # Даты и время
    session_date = Column(DateTime, nullable=False)  # Дата сеанса
    appointment_date = Column(DateTime, nullable=False)  # Дата записи
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Статус
    is_completed = Column(Boolean, default=False)
    payment_received = Column(Boolean, default=False)

    # Видения в чаинках
    symbols_seen = Column(Text)  # JSON строка с увиденными символами

    def __repr__(self):
        return f"<TeaDivinationSession(client='{self.student_name}', date={self.session_date})>"