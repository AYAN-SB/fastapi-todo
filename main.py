from typing import Annotated, Optional

from fastapi import FastAPI, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

import models
from database import SessionLocal, engine
from models import Todos,Users
from router import auth, admin
from router.auth import get_current_user

app = FastAPI(
    title="Todo API"
)

# Create Database Tables
models.Base.metadata.create_all(bind=engine)

# Include Routers
app.include_router(auth.router)
app.include_router(admin.router)


# ==========================
# Database Dependency
# ==========================

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


db_dependency = Annotated[Session, Depends(get_db)]
user_dependency = Annotated[dict, Depends(get_current_user)]


# ==========================
# Pydantic Models
# ==========================

class Todo(BaseModel):
    title: str
    description: str = Field(max_length=100)
    priority: int = Field(gt=0, lt=6)
    completed: bool = False


class TodoUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = Field(default=None, max_length=100)
    priority: Optional[int] = Field(default=None, gt=0, lt=6)
    completed: Optional[bool] = None


# ==========================
# Home
# ==========================

@app.get("/")
def home():
    return {
        "message": "Todo API is running"
    }


# ==========================
# Get All Todos
# ==========================

@app.get("/todos")
def read_todos(
    user: user_dependency,
    db: db_dependency
):
    return db.query(Todos).filter(
        Todos.owner_id == user["id"]
    ).all()


# ==========================
# Get Todo By ID
# ==========================

@app.get("/todo/{todo_id}")
def read_todo(
    todo_id: int,
    user: user_dependency,
    db: db_dependency
):
    todo = db.query(Todos).filter(
        Todos.id == todo_id,
        Todos.owner_id == user["id"]
    ).first()

    if todo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Todo not found"
        )

    return todo


# ==========================
# Create Todo
# ==========================

@app.post("/create", status_code=status.HTTP_201_CREATED)
def create_todo(
    new_todo: Todo,
    user: user_dependency,
    db: db_dependency
):
    todo = Todos(
        title=new_todo.title,
        description=new_todo.description,
        priority=new_todo.priority,
        completed=new_todo.completed,
        owner_id=user["id"]
    )

    db.add(todo)
    db.commit()
    db.refresh(todo)

    return todo


# ==========================
# Update Todo
# ==========================

@app.put("/edit/{todo_id}")
def update_todo(
    todo_id: int,
    update_todo: TodoUpdate,
    user: user_dependency,
    db: db_dependency
):
    todo = db.query(Todos).filter(
        Todos.id == todo_id,
        Todos.owner_id == user["id"]
    ).first()

    if todo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Todo not found"
        )

    update_data = update_todo.model_dump(exclude_unset=True)

    for key, value in update_data.items():
        setattr(todo, key, value)

    db.commit()
    db.refresh(todo)

    return todo


# ==========================
# Delete Todo
# ==========================

@app.delete("/delete/{todo_id}")
def delete_todo(
    todo_id: int,
    user: user_dependency,
    db: db_dependency
):
    todo = db.query(Todos).filter(
        Todos.id == todo_id,
        Todos.owner_id == user["id"]
    ).first()

    if todo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Todo not found"
        )

    db.delete(todo)
    db.commit()

    return {
        "message": "Todo deleted successfully"
    }
    
    
@app.get('/user')
def get_user(user: user_dependency, db : db_dependency):
    
    if user is None:
        raise HTTPException(status_code=401, detail='Failed auth')
    
    return db.query(Users).filter(Users.id == user.get('id')).first()