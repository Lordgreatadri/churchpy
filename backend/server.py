from fastapi import FastAPI, APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timedelta
import jwt
import bcrypt

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI(title="Church Management System")

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Security
security = HTTPBearer()
SECRET_KEY = "church_management_secret_key_2025"  # In production, use environment variable

# Define Models
class UserRole(str):
    ADMIN = "admin"
    MEMBER = "member"
    VOLUNTEER = "volunteer"

class User(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    email: EmailStr
    phone: Optional[str] = None
    role: str = UserRole.ADMIN  # admin, member, volunteer
    password_hash: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

class UserCreate(BaseModel):
    name: str
    email: EmailStr
    phone: Optional[str] = None
    role: str = UserRole.MEMBER
    password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class Event(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    description: str
    date_time: datetime
    location: str
    max_participants: Optional[int] = None
    created_by: str  # user_id
    created_at: datetime = Field(default_factory=datetime.utcnow)
    image_url: Optional[str] = None

class EventCreate(BaseModel):
    title: str
    description: str
    date_time: datetime
    location: str
    max_participants: Optional[int] = None
    image_url: Optional[str] = None

class EventUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    date_time: Optional[datetime] = None
    location: Optional[str] = None
    max_participants: Optional[int] = None
    image_url: Optional[str] = None

class Registration(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    event_id: str
    user_id: str
    user_name: str
    user_email: str
    registration_date: datetime = Field(default_factory=datetime.utcnow)

class RegistrationCreate(BaseModel):
    user_name: str
    user_email: EmailStr
    phone: Optional[str] = None

# Helper functions
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(hours=24)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm="HS256")
    return encoded_jwt

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=["HS256"])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid authentication")
        
        user = await db.users.find_one({"id": user_id})
        if user is None:
            raise HTTPException(status_code=401, detail="User not found")
        
        return User(**user)
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid authentication")

# Initialize admin user
async def create_admin_user():
    admin_exists = await db.users.find_one({"email": "admin@church.com"})
    if not admin_exists:
        admin_user = User(
            name="Church Administrator",
            email="admin@church.com",
            role=UserRole.ADMIN,
            password_hash=hash_password("admin123")
        )
        await db.users.insert_one(admin_user.dict())
        logger.info("Admin user created: admin@church.com / admin123")

# Authentication endpoints
@api_router.post("/auth/login")
async def login(user_login: UserLogin):
    user = await db.users.find_one({"email": user_login.email})
    if not user or not verify_password(user_login.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    access_token = create_access_token(data={"sub": user["id"]})
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "role": user["role"]
        }
    }

@api_router.get("/auth/me")
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    return current_user

# User endpoints
@api_router.post("/users", response_model=User)
async def create_user(user_data: UserCreate, current_user: User = Depends(get_current_user)):
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Only admins can create users")
    
    # Check if user already exists
    existing_user = await db.users.find_one({"email": user_data.email})
    if existing_user:
        raise HTTPException(status_code=400, detail="User already exists")
    
    user = User(
        name=user_data.name,
        email=user_data.email,
        phone=user_data.phone,
        role=user_data.role,
        password_hash=hash_password(user_data.password)
    )
    await db.users.insert_one(user.dict())
    return user

@api_router.get("/users", response_model=List[User])
async def get_users(current_user: User = Depends(get_current_user)):
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Only admins can view all users")
    
    users = await db.users.find({}, {"password_hash": 0}).to_list(1000)
    return [User(**user) for user in users]

# Event endpoints
@api_router.post("/events", response_model=Event)
async def create_event(event_data: EventCreate, current_user: User = Depends(get_current_user)):
    if current_user.role not in [UserRole.ADMIN, UserRole.VOLUNTEER]:
        raise HTTPException(status_code=403, detail="Only admins and volunteers can create events")
    
    event = Event(
        title=event_data.title,
        description=event_data.description,
        date_time=event_data.date_time,
        location=event_data.location,
        max_participants=event_data.max_participants,
        created_by=current_user.id,
        image_url=event_data.image_url
    )
    await db.events.insert_one(event.dict())
    return event

@api_router.get("/events", response_model=List[Event])
async def get_events():
    events = await db.events.find().sort("date_time", 1).to_list(1000)
    return [Event(**event) for event in events]

@api_router.get("/events/{event_id}", response_model=Event)
async def get_event(event_id: str):
    event = await db.events.find_one({"id": event_id})
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    return Event(**event)

@api_router.put("/events/{event_id}", response_model=Event)
async def update_event(event_id: str, event_update: EventUpdate, current_user: User = Depends(get_current_user)):
    event = await db.events.find_one({"id": event_id})
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    
    if current_user.role != UserRole.ADMIN and event["created_by"] != current_user.id:
        raise HTTPException(status_code=403, detail="You can only edit your own events")
    
    update_data = {k: v for k, v in event_update.dict().items() if v is not None}
    if update_data:
        await db.events.update_one({"id": event_id}, {"$set": update_data})
    
    updated_event = await db.events.find_one({"id": event_id})
    return Event(**updated_event)

@api_router.delete("/events/{event_id}")
async def delete_event(event_id: str, current_user: User = Depends(get_current_user)):
    event = await db.events.find_one({"id": event_id})
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    
    if current_user.role != UserRole.ADMIN and event["created_by"] != current_user.id:
        raise HTTPException(status_code=403, detail="You can only delete your own events")
    
    await db.events.delete_one({"id": event_id})
    await db.registrations.delete_many({"event_id": event_id})
    return {"message": "Event deleted successfully"}

# Registration endpoints
@api_router.post("/events/{event_id}/register", response_model=Registration)
async def register_for_event(event_id: str, registration_data: RegistrationCreate):
    event = await db.events.find_one({"id": event_id})
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    
    # Check if already registered
    existing_registration = await db.registrations.find_one({
        "event_id": event_id,
        "user_email": registration_data.user_email
    })
    if existing_registration:
        raise HTTPException(status_code=400, detail="Already registered for this event")
    
    # Check capacity
    if event.get("max_participants"):
        registration_count = await db.registrations.count_documents({"event_id": event_id})
        if registration_count >= event["max_participants"]:
            raise HTTPException(status_code=400, detail="Event is full")
    
    registration = Registration(
        event_id=event_id,
        user_id=str(uuid.uuid4()),  # Generate temp user ID for non-authenticated registrations
        user_name=registration_data.user_name,
        user_email=registration_data.user_email
    )
    await db.registrations.insert_one(registration.dict())
    return registration

@api_router.get("/events/{event_id}/registrations", response_model=List[Registration])
async def get_event_registrations(event_id: str, current_user: User = Depends(get_current_user)):
    if current_user.role not in [UserRole.ADMIN, UserRole.VOLUNTEER]:
        raise HTTPException(status_code=403, detail="Only admins and volunteers can view registrations")
    
    registrations = await db.registrations.find({"event_id": event_id}).to_list(1000)
    return [Registration(**reg) for reg in registrations]

@api_router.get("/dashboard/stats")
async def get_dashboard_stats(current_user: User = Depends(get_current_user)):
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Only admins can view dashboard stats")
    
    total_events = await db.events.count_documents({})
    total_users = await db.users.count_documents({})
    total_registrations = await db.registrations.count_documents({})
    
    # Upcoming events
    upcoming_events = await db.events.count_documents({
        "date_time": {"$gte": datetime.utcnow()}
    })
    
    return {
        "total_events": total_events,
        "total_users": total_users,
        "total_registrations": total_registrations,
        "upcoming_events": upcoming_events
    }

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("startup")
async def startup_event():
    await create_admin_user()

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
