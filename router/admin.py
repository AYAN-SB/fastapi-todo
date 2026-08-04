from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import SessionLocal
from models import Todos
from router.auth import get_current_user

router = APIRouter(
    prefix="/admin",
    tags=["Admin"]
)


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
# Admin Authorization
# ==========================

def admin_required(user: user_dependency):
    if user["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    return user


admin_dependency = Annotated[dict, Depends(admin_required)]


# ==========================
# Get All Todos
# ==========================

@router.get("/todo", status_code=status.HTTP_200_OK)
def read_all_todos(
    user: admin_dependency,
    db: db_dependency
):
    return db.query(Todos).all()


# ==========================
# Get Todo By ID
# ==========================

@router.get("/todo/{todo_id}", status_code=status.HTTP_200_OK)
def read_todo(
    todo_id: int,
    user: admin_dependency,
    db: db_dependency
):
    todo = db.query(Todos).filter(
        Todos.id == todo_id
    ).first()

    if todo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Todo not found"
        )

    return todo


# ==========================
# Delete Todo
# ==========================

@router.delete("/todo/{todo_id}", status_code=status.HTTP_200_OK)
def delete_todo(
    todo_id: int,
    user: admin_dependency,
    db: db_dependency
):
    todo = db.query(Todos).filter(
        Todos.id == todo_id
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