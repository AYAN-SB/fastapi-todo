from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import SessionLocal
from models import Users
from typing import Optional
router = APIRouter(tags=["Authentication"])

# ==========================
# JWT Configuration
# ==========================

SECRET_KEY = "a5b4d6e2c9d8f7a1b3e4f5a6b7c8d9e0f123456789abcdef0123456789abcdef"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

bcrypt_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

oauth2_bearer = OAuth2PasswordBearer(tokenUrl="/token")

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


# ==========================
# Pydantic Model
# ==========================

class CreateUserRequest(BaseModel):
    email: str
    username: str
    firstname: str
    lastname: str
    password: str
    role: str
    phone_number: str


class UpdateUserRequest(BaseModel):
    email: Optional[str] = None
    firstname: Optional[str] = None
    lastname: Optional[str] = None
    phone_number: Optional[str] = None
   
   
   
class UpdatePassword(BaseModel):
    current_password : str
    new_password : str
# ==========================
# Authentication Functions
# ==========================

def authenticate_user(username: str, password: str, db: Session):
    user = db.query(Users).filter(
        Users.username == username
    ).first()

    if user is None:
        return None

    if not bcrypt_context.verify(password, user.hash_password):
        return None

    return user


def create_access_token(user: Users):
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": user.username,
        "id": user.id,
        "role": user.role,
        "exp": expire
    }

    return jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM
    )


def get_current_user(
    token: Annotated[str, Depends(oauth2_bearer)]
):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        username = payload.get("sub")
        user_id = payload.get("id")
        role = payload.get("role")

        if username is None or user_id is None:
            raise credentials_exception

        return {
            "username": username,
            "id": user_id,
            "role": role
        }

    except JWTError:
        raise credentials_exception

# ==========================
# Register User
# ==========================

@router.post(
    "/createuser",
    status_code=status.HTTP_201_CREATED
)
def create_user(
    new_user: CreateUserRequest,
    db: db_dependency
):
    existing_user = db.query(Users).filter(
        (Users.username == new_user.username)
        | (Users.email == new_user.email)
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username or Email already exists"
        )

    user = Users(
        email=new_user.email,
        username=new_user.username,
        firstname=new_user.firstname,
        lastname=new_user.lastname,
        hash_password=bcrypt_context.hash(new_user.password),
        is_active=True,
        role=new_user.role,
        phone_number = new_user.phone_number
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "message": "User created successfully"
    }
    
    
    
user_dependency = Annotated[dict, Depends(get_current_user)]
# ==========================
# Login
# ==========================

@router.post("/token")
def login(
    form_data: Annotated[
        OAuth2PasswordRequestForm,
        Depends()
    ],
    db: db_dependency
):
    user = authenticate_user(
        form_data.username,
        form_data.password,
        db
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password"
        )

    token = create_access_token(user)

    return {
        "access_token": token,
        "token_type": "bearer"
    }
    
    



@router.put("/update-user", status_code=status.HTTP_200_OK)
def update_user(
    update_user: UpdateUserRequest,
    user: user_dependency,
    db: db_dependency
):
    db_user = db.query(Users).filter(
        Users.id == user["id"]
    ).first()

    if db_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    update_data = update_user.model_dump(exclude_unset=True)

    if "email" in update_data:
        existing_email = db.query(Users).filter(
            Users.email == update_data["email"],
            Users.id != user["id"]
        ).first()

        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already exists"
            )

    if "phone_number" in update_data:
        existing_phone = db.query(Users).filter(
            Users.phone_number == update_data["phone_number"],
            Users.id != user["id"]
        ).first()

        if existing_phone:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Phone number already exists"
            )

    for key, value in update_data.items():
        setattr(db_user, key, value)

    db.commit()
    db.refresh(db_user)

    return {
        "message": "User updated successfully",
        "user": {
            "id": db_user.id,
            "username": db_user.username,
            "email": db_user.email,
            "firstname": db_user.firstname,
            "lastname": db_user.lastname,
            "phone_number": db_user.phone_number,
            "role": db_user.role
        }
    }
    
    
    
@router.put("/update-password", status_code=status.HTTP_200_OK)
def change_password(
    password_data: UpdatePassword,
    user: user_dependency,
    db: db_dependency
):
    db_user = db.query(Users).filter(
        Users.id == user["id"]
    ).first()

    if db_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

  
    if not bcrypt_context.verify(
        password_data.current_password,
        db_user.hash_password
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect"
        )

    
    if bcrypt_context.verify(
        password_data.new_password,
        db_user.hash_password
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from current password"
        )

    
    db_user.hash_password = bcrypt_context.hash(
        password_data.new_password
    )

    db.commit()

    return {
        "message": "Password changed successfully"
    }