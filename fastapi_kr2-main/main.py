from fastapi import FastAPI, HTTPException, status, Response, Request, Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, Field, validator
from typing import Optional, List
from datetime import datetime, timezone
import uuid
import itsdangerous
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature

# ==================== ИНИЦИАЛИЗАЦИЯ ПРИЛОЖЕНИЯ ====================
app = FastAPI()

# Секретный ключ для подписи cookie (в реальном проекте храните в .env)
SECRET_KEY = "super_secret_key_change_in_production"
serializer = URLSafeTimedSerializer(SECRET_KEY)

# ==================== ЗАДАНИЕ 3.1: Модели Пользователя ====================
class UserCreate(BaseModel):
    name: str = Field(..., description="Имя пользователя")
    email: EmailStr = Field(..., description="Email адрес")
    age: Optional[int] = Field(None, ge=0, description="Возраст (положительное число)")
    is_subscribed: Optional[bool] = Field(False, description="Подписка на рассылку")

class UserResponse(UserCreate):
    pass

# ==================== ЗАДАНИЕ 3.2: Модели Продуктов и Данные ====================
class Product(BaseModel):
    product_id: int
    name: str
    category: str
    price: float

sample_products = [
    Product(product_id=123, name="Smartphone", category="Electronics", price=599.99),
    Product(product_id=456, name="Phone Case", category="Accessories", price=19.99),
    Product(product_id=789, name="Iphone", category="Electronics", price=1299.99),
    Product(product_id=101, name="Headphones", category="Accessories", price=99.99),
    Product(product_id=202, name="Smartwatch", category="Electronics", price=299.99),
]

# ==================== ЗАДАНИЕ 5.5: Модель для Заголовков (CommonHeaders) ====================
class CommonHeaders(BaseModel):
    user_agent: str = Header(..., description="User-Agent")
    accept_language: str = Header(..., description="Accept-Language")

    # Валидация формата Accept-Language (опционально по заданию 5.5)
    @validator('accept_language')
    def validate_accept_language(cls, v):
        if not v or len(v) < 2:
            raise ValueError("Неверный формат Accept-Language")
        return v

# ==================== МАРШРУТЫ ====================

# --- Задание 3.1: Создание пользователя ---
@app.post("/create_user", response_model=UserResponse)
async def create_user(user: UserCreate):
    return user

# --- Задание 3.2: Получение продукта по ID ---
@app.get("/product/{product_id}")
async def get_product(product_id: int):
    for product in sample_products:
        if product.product_id == product_id:
            return product
    raise HTTPException(status_code=404, detail="Product not found")

# --- Задание 3.2: Поиск продуктов ---
@app.get("/products/search")
async def search_products(keyword: str, category: Optional[str] = None, limit: int = 10):
    results = []
    for product in sample_products:
        if keyword.lower() in product.name.lower():
            if category and category.lower() != product.category.lower():
                continue
            results.append(product)
            if len(results) >= limit:
                break
    return results

# --- Задания 5.1-5.3: Логин и работа с cookie ---
@app.post("/login")
async def login(response: Response, username: str, password: str):
    if username == "user123" and password == "password123":
        user_id = str(uuid.uuid4())
        now = int(datetime.now().timestamp())
        payload = {"user_id": user_id, "last_activity": now}
        token = serializer.dumps(payload)
        
        response.set_cookie(
            key="session_token",
            value=token,
            httponly=True,
            max_age=300,  # 5 минут
            secure=False  # Для тестирования localhost
        )
        return {"message": "Login successful", "session_token": token}
    
    raise HTTPException(status_code=401, detail="Invalid credentials")

def verify_session(cookie_value: str):
    try:
        payload = serializer.loads(cookie_value, max_age=300)
        return payload
    except (SignatureExpired, BadSignature):
        return None

@app.get("/profile")
async def get_profile(request: Request, response: Response):
    cookie = request.cookies.get("session_token")
    
    if not cookie:
        raise HTTPException(status_code=401, detail={"message": "Unauthorized"})
    
    payload = verify_session(cookie)
    
    if not payload:
        raise HTTPException(status_code=401, detail={"message": "Session expired"})
    
    last_activity = payload.get("last_activity")
    now = int(datetime.now().timestamp())
    diff = now - last_activity
    
    # Логика продления сессии (Задание 5.3)
    if diff > 300:
        # Прошло больше 5 минут -> доступ запрещен
        raise HTTPException(status_code=401, detail={"message": "Session expired"})
    elif diff >= 180:
        # Прошло от 3 до 5 минут -> продлеваем сессию
        new_payload = {"user_id": payload["user_id"], "last_activity": now}
        new_token = serializer.dumps(new_payload)
        response.set_cookie(
            key="session_token",
            value=new_token,
            httponly=True,
            max_age=300,
            secure=False
        )
    
    return {"user_id": payload["user_id"], "message": "Profile accessed successfully"}

# --- Задания 5.4 и 5.5: Работа с заголовками ---
@app.get("/headers")
async def get_headers(headers: CommonHeaders):
    return {
        "User-Agent": headers.user_agent,
        "Accept-Language": headers.accept_language
    }

@app.get("/info")
async def get_info(headers: CommonHeaders, response: Response):
    current_time = datetime.now(timezone.utc).isoformat()
    response.headers["X-Server-Time"] = current_time
    
    return {
        "message": "Добро пожаловать! Ваши заголовки успешно обработаны.",
        "headers": {
            "User-Agent": headers.user_agent,
            "Accept-Language": headers.accept_language
        }
    }