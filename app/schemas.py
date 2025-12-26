from pydantic import BaseModel, Field, validator
from datetime import datetime
from typing import Optional, List
import json


class TeaSymbol(BaseModel):
    """Модель для символа в чаинках"""
    symbol: str
    meaning: str
    position: str  # Дно, стенка, край


class TeaDivinationCreate(BaseModel):
    """Схема для создания новой записи на гадание"""
    student_name: str = Field(..., min_length=2, max_length=100, description="Имя студента")
    student_house: Optional[str] = Field("Не распределен", description="Факультет Хогвартса")
    tea_type: str = Field(..., description="Вид чая (Эрл Грей, Улун, Ассам и т.д.)")
    cup_shape: Optional[str] = Field("Классическая", description="Форма чайной чашки")
    session_date: datetime = Field(..., description="Дата и время сеанса гадания")
    symbols_seen: Optional[List[TeaSymbol]] = Field([], description="Увиденные символы")

    @validator('session_date')
    def validate_future_date(cls, v):
        """Проверка, что сеанс не в прошлом"""
        if v < datetime.now():
            raise ValueError("Маховик времени - редкая вещь, поэтому дата сеанса не может быть в прошлом!")
        return v


class TeaDivinationUpdate(BaseModel):
    """Схема для обновления записи"""
    student_name: Optional[str] = None
    student_house: Optional[str] = None
    tea_type: Optional[str] = None
    cup_shape: Optional[str] = None
    reading_result: Optional[str] = None
    session_date: Optional[datetime] = None
    is_completed: Optional[bool] = None
    payment_received: Optional[bool] = None
    symbols_seen: Optional[List[TeaSymbol]] = None

    @validator('session_date')
    def validate_future_date(cls, v):
        if v and v < datetime.now():
            raise ValueError("Маховик времени - редкая вещь, поэтому дата сеанса не может быть в прошлом!")
        return v


class TeaDivinationResponse(BaseModel):
    """Схема для ответа API"""
    id: int
    student_name: str
    student_house: str
    tea_type: str
    cup_shape: str
    reading_result: Optional[str]
    session_date: datetime
    appointment_date: datetime
    is_completed: bool
    payment_received: bool
    symbols_seen: Optional[str]
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


class RescheduleRequest(BaseModel):
    """Схема для переноса сеанса"""
    new_date: datetime

    @validator('new_date')
    def validate_future_date(cls, v):
        if v < datetime.now():
            raise ValueError("Маховик времени - редкая вещь, поэтому новая дата сеанса не может быть в прошлом!")
        return v