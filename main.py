from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import create_engine, Column, String, Numeric, DateTime, Enum
from sqlalchemy.orm import sessionmaker, declarative_base, Session
from decimal import Decimal
from datetime import datetime
import uuid
import enum

# --- База данных (SQLite, файл рядом) ---
engine = create_engine("sqlite:///./fintech.db", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- Модель ---
class PaymentStatus(str, enum.Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    REFUNDED = "refunded"

class Payment(Base):
    __tablename__ = "payments"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    idempotency_key = Column(String, unique=True, nullable=False, index=True)
    amount = Column(Numeric(10, 2), nullable=False)
    currency = Column(String(3), default="RUB")
    card_last4 = Column(String(4), nullable=False)
    status = Column(Enum(PaymentStatus), default=PaymentStatus.PENDING)
    created_at = Column(DateTime, default=datetime.utcnow)

Base.metadata.create_all(bind=engine)

# --- Схемы ---
def luhn_check(card_number: str) -> bool:
    digits = [int(d) for d in card_number][::-1]
    total = 0
    for i, d in enumerate(digits):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0

class PaymentCreate(BaseModel):
    amount: Decimal = Field(..., gt=0)
    currency: str = Field(default="RUB", max_length=3)
    card_number: str = Field(..., min_length=13, max_length=19)
    idempotency_key: str = Field(..., min_length=1, max_length=64)

    @field_validator("card_number")
    @classmethod
    def validate_card(cls, v: str) -> str:
        digits = v.replace(" ", "")
        if not digits.isdigit():
            raise ValueError("Номер карты должен содержать только цифры")
        if not luhn_check(digits):
            raise ValueError("Неверный номер карты (проверка Луна)")
        return digits

class PaymentResponse(BaseModel):
    id: str
    amount: Decimal
    currency: str
    card_last4: str
    status: PaymentStatus
    created_at: datetime

    class Config:
        from_attributes = True

# --- Приложение ---
app = FastAPI(
    title="Fintech Payment Service",
    description="Учебный проект по эксплуатационной практике",
    version="1.0.0"
)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/api/v1/payments/", response_model=PaymentResponse, status_code=201)
def create_payment(payload: PaymentCreate, db: Session = Depends(get_db)):
    existing = db.query(Payment).filter(Payment.idempotency_key == payload.idempotency_key).first()
    if existing:
        return existing
    payment = Payment(
        idempotency_key=payload.idempotency_key,
        amount=payload.amount,
        currency=payload.currency,
        card_last4=payload.card_number[-4:],
        status=PaymentStatus.COMPLETED
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)
    return payment

@app.get("/api/v1/payments/{payment_id}", response_model=PaymentResponse)
def get_payment(payment_id: str, db: Session = Depends(get_db)):
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Платёж не найден")
    return payment

@app.post("/api/v1/payments/{payment_id}/refund", response_model=PaymentResponse)
def refund_payment(payment_id: str, db: Session = Depends(get_db)):
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment or payment.status != PaymentStatus.COMPLETED:
        raise HTTPException(status_code=400, detail="Возврат невозможен")
    payment.status = PaymentStatus.REFUNDED
    db.commit()
    db.refresh(payment)
    return payment