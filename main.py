from fastapi import FastAPI, Depends, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session
from database.db import Base, engine, get_db
from users.models import User
from tasks.models import Task
from users.schemas import UserRegister, UserLogin, UserPublic, UserRole, UserUpdate, UserChangePassword
from tasks.shcemas import TaskCreate, TaskUpdate, TaskInDB, TaskStatus
from auth import create_access_token, decode_token
from websocket_manager import manager
from fastapi.middleware.cors import CORSMiddleware
from typing import List
from fastapi.responses import HTMLResponse, RedirectResponse
import logging
from passlib.context import CryptContext
import json

logging.basicConfig(level=logging.INFO)

# Контекст для хэширования паролей
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Создание экземпляра FastAPI
app = FastAPI(title="TaskManager")

# Настройка CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5500", "null"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Создание таблиц в базе данных
Base.metadata.create_all(bind=engine)

# Зависимость для получения текущего пользователя из cookie
def get_current_user_from_cookie(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(status_code=401, detail="Не аутентифицирован (нет токена)")
    
    token_value = token.replace("Bearer ", "")
    payload = decode_token(token_value)
    if not payload:
        raise HTTPException(status_code=401, detail="Неверный токен")

    user_id_str = payload.get("sub")
    if user_id_str is None:
        raise HTTPException(status_code=401, detail="Неверный токен, отсутствует 'sub'")
    
    try:
        user_id = int(user_id_str)
    except ValueError:
        raise HTTPException(status_code=401, detail="Неверный ID пользователя в токене")
    
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="Пользователь по токену не найден")
    return user

# Эндпоинт для регистрации нового пользователя
@app.post("/register")
def register(user_data: UserRegister, response: Response, db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.login == user_data.login).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Пользователь с таким логином уже существует")
    
    hashed_password = pwd_context.hash(user_data.password)
    new_user = User(name=user_data.name, login=user_data.login, password=hashed_password, role=user_data.role)
    
    new_user.email = user_data.email
    new_user.phone = user_data.phone
    new_user.department = user_data.department

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    access_token = create_access_token(data={"sub": str(new_user.id)})
    
    response.set_cookie(
        key="access_token",
        value=f"Bearer {access_token}",
        httponly=True,
        max_age=1800,
        expires=1800,
        secure=False,
        samesite="lax",
        path="/"
    )
    return {"message": "Регистрация прошла успешно!"}

# Эндпоинт для входа пользователя в систему
@app.post("/login")
def login(form_data: UserLogin, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.login == form_data.login).first()
    
    if not user or not pwd_context.verify(form_data.password, user.password):
        raise HTTPException(status_code=401, detail="Неверный логин или пароль")
    
    access_token = create_access_token(data={"sub": str(user.id)})
    
    response.set_cookie(
        key="access_token",
        value=f"Bearer {access_token}",
        httponly=True,
        max_age=1800,
        expires=1800,
        secure=False, 
        samesite="lax",
        path="/"
    )
    return {"message": "Вход выполнен успешно!"}

# Эндпоинт для выхода пользователя из системы
@app.post("/logout")
def logout_user(response: Response):
    response.delete_cookie(key="access_token", httponly=True, secure=False, samesite="lax", path="/")
    return {"message": "Вы успешно вышли из системы"}

# Эндпоинт для получения роли текущего пользователя
@app.get("/my-role", response_model=UserPublic)
def get_my_role_endpoint(current_user: User = Depends(get_current_user_from_cookie)):
    return current_user

# Эндпоинт для получения списка всех пользователей
@app.get("/users", response_model=List[UserPublic])
def get_all_users(db: Session = Depends(get_db), current_user: User = Depends(get_current_user_from_cookie)):
    users = db.query(User).all()
    return users

# Эндпоинт для создания новой задачи
@app.post("/tasks", response_model=TaskInDB, status_code=201)
async def create_task_endpoint(
    task_data: TaskCreate, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    if current_user.role not in [UserRole.ADMIN]:
        raise HTTPException(status_code=403, detail="Только администратор может создавать задачи")

    new_task = Task(**task_data.model_dump(exclude={'send_notification'}))
    db.add(new_task)
    db.commit()
    db.refresh(new_task)

    if task_data.send_notification and new_task.employee_id:
        await manager.send_notification(
            new_task.employee_id,
            json.dumps({
                "type": "new_task_assigned",
                "message": f"Вам назначена новая задача: '{new_task.title}'",
                "task": TaskInDB.from_orm(new_task).model_dump_json()
            })
        )
    return new_task

# Эндпоинт для получения списка задач
@app.get("/tasks", response_model=List[TaskInDB])
def get_all_tasks_endpoint(
    db: Session = Depends(get_db), 
    current_user: User = Depends(get_current_user_from_cookie)
):
    if current_user.role == UserRole.ADMIN:
        tasks = db.query(Task).all()
    elif current_user.role == UserRole.EMPLOYEE:
        tasks = db.query(Task).filter(Task.employee_id == current_user.id).all()
    else:
        tasks = [] 
    return tasks

# Эндпоинт для получения профиля текущего пользователя
@app.get("/profile", response_model=UserPublic)
def get_user_profile(current_user: User = Depends(get_current_user_from_cookie)):
    return current_user

# Эндпоинт для обновления профиля пользователя
@app.put("/profile", response_model=UserPublic)
def update_profile(
    user_update: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    update_data = user_update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        if key == "login" and value != current_user.login:
            existing_user = db.query(User).filter(User.login == value).first()
            if existing_user and existing_user.id != current_user.id:
                raise HTTPException(status_code=400, detail="Логин уже занят")
        setattr(current_user, key, value)

    db.commit()
    db.refresh(current_user)
    return current_user

# Эндпоинт для смены пароля
@app.put("/change-password")
def change_password(
    password_data: UserChangePassword,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    if not pwd_context.verify(password_data.current_password, current_user.password):
        raise HTTPException(status_code=400, detail="Неверный текущий пароль")

    if password_data.new_password != password_data.confirm_new_password:
        raise HTTPException(status_code=400, detail="Новый пароль и подтверждение не совпадают")

    hashed_new_password = pwd_context.hash(password_data.new_password)
    current_user.password = hashed_new_password

    db.commit()
    db.refresh(current_user)

    return {"message": "Пароль успешно изменен"}

# Эндпоинт для получения задачи по ID
@app.get("/tasks/{task_id}", response_model=TaskInDB)
def get_task_by_id_endpoint(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    db_task = db.query(Task).filter(Task.id == task_id).first()
    if not db_task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    if current_user.role != UserRole.ADMIN and db_task.employee_id != current_user.id:
        raise HTTPException(status_code=403, detail="У вас нет прав для просмотра этой задачи")
    return db_task

# Эндпоинт для обновления задачи
@app.put("/tasks/{task_id}", response_model=TaskInDB)
async def update_task_endpoint(
    task_id: int, 
    task_update_data: TaskUpdate, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    db_task = db.query(Task).filter(Task.id == task_id).first()
    if not db_task:
        raise HTTPException(status_code=404, detail="Задача не найдена")

    # Проверка: только администратор может завершать задачи
    if task_update_data.status == TaskStatus.COMPLETED and db_task.status != TaskStatus.COMPLETED:
        if current_user.role == UserRole.EMPLOYEE:
            raise HTTPException(status_code=403, detail="Только администратор может завершать задачи.")

    if current_user.role != UserRole.ADMIN and db_task.employee_id != current_user.id:
         raise HTTPException(status_code=403, detail="У вас нет прав для редактирования этой задачи")

    update_data = task_update_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_task, key, value)
    
    db.commit()
    db.refresh(db_task)
    
    if db_task.employee_id:
         await manager.send_notification(
             db_task.employee_id,
             json.dumps({
                 "type": "task_updated",
                 "message": f"Задача '{db_task.title}' обновлена. Новый статус: {db_task.status.value}",
                 "task": TaskInDB.from_orm(db_task).model_dump_json()
             })
         )
    return db_task

# Эндпоинт для удаления задачи
@app.delete("/tasks/{task_id}", status_code=204)
async def delete_task_endpoint(
    task_id: int, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie)
):
    db_task = db.query(Task).filter(Task.id == task_id).first()
    if not db_task:
        raise HTTPException(status_code=404, detail="Задача не найдена")

    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Только администратор может удалять задачи")
    
    employee_id_to_notify = db_task.employee_id
    task_title_to_notify = db_task.title

    db.delete(db_task)
    db.commit()

    await manager.send_notification(
        current_user.id,
        json.dumps({
            "type": "task_deleted",
            "message": f"Задача '{task_title_to_notify}' была удалена.",
            "task_id": task_id
        })
    )

    if employee_id_to_notify:
        await manager.send_notification(
            employee_id_to_notify,
            json.dumps({
                "type": "task_deleted",
                "message": f"Задача '{task_title_to_notify}' была удалена.",
                "task_id": task_id
            })
        )
    return Response(status_code=204)

# Эндпоинт для WebSocket соединения
@app.websocket("/ws/{user_id}")
async def websocket_endpoint(websocket: WebSocket, user_id: int):
    await manager.connect(websocket, user_id)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(user_id)
        print(f"User {user_id} disconnected from WebSocket")
