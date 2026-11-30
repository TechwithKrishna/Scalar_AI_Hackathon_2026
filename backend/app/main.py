from pathlib import Path
from datetime import datetime
import os, uuid, shutil

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text, func
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from sqlalchemy.exc import OperationalError

BASE_DIR = Path(__file__).resolve().parents[2]
STATIC_DIR = BASE_DIR / "frontend"
UPLOAD_DIR = BASE_DIR / "backend" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./civicsathi.db")
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()

class Complaint(Base):
    __tablename__ = "complaints"
    id = Column(Integer, primary_key=True, index=True)
    ticket_id = Column(String(24), unique=True, index=True, nullable=False)
    title = Column(String(180), nullable=False)
    issue_type = Column(String(60), nullable=False)
    description = Column(Text, nullable=False)
    severity = Column(String(20), default="Medium")
    status = Column(String(30), default="Submitted")
    department = Column(String(120), nullable=False)
    language = Column(String(10), default="en")
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    image_path = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

Base.metadata.create_all(bind=engine)

app = FastAPI(title="CivicSathi AI", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "CivicSathi AI"}

def serialize(c):
    return {
        "id": c.id, "ticket_id": c.ticket_id, "title": c.title,
        "issue_type": c.issue_type, "description": c.description,
        "severity": c.severity, "status": c.status, "department": c.department,
        "language": c.language, "latitude": c.latitude, "longitude": c.longitude,
        "image_url": f"/uploads/{Path(c.image_path).name}" if c.image_path else None,
        "created_at": c.created_at.isoformat() if c.created_at else None,
        "updated_at": c.updated_at.isoformat() if c.updated_at else None
    }

def department_for(issue):
    return {
        "Pothole": "Roads & Engineering Department",
        "Garbage": "Solid Waste Management Department",
        "Water Leakage": "Water Supply Department",
        "Streetlight": "Electrical / Streetlight Department",
        "Drainage": "Stormwater & Drainage Department",
        "Other": "Municipal Grievance Cell"
    }.get(issue, "Municipal Grievance Cell")

@app.post("/api/ai/analyze")
async def analyze(image: UploadFile = File(...), description: str = Form("")):
    # Demo-safe baseline: AI key is optional. Real Gemini integration can be added later.
    # Prioritize specific issue terms. Avoid matching generic words such as
    # "road" before "trash on road", which caused false pothole classifications.
    name = (image.filename or "").lower()
    text = f"{name} {description.lower()}"
    rules = [
        (("garbage", "trash", "waste", "litter", "dump"), "Garbage"),
        (("water leak", "water leakage", "pipe leak", "leaking pipe", "leak", "waterlogging"), "Water Leakage"),
        (("streetlight", "street light", "lamp post", "dark street", "light pole"), "Streetlight"),
        (("drain", "sewer", "blocked manhole", "overflowing manhole"), "Drainage"),
        (("pothole", "road damage", "broken road", "damaged road", "crater"), "Pothole"),
    ]
    issue = "Other"
    for keywords, category in rules:
        if any(key in text for key in keywords):
            issue = category
            break
    severity = "High" if issue in ("Pothole", "Water Leakage", "Drainage") else "Medium"
    return {
        "issue_type": issue, "severity": severity,
        "department": department_for(issue),
        "suggested_title": f"{issue} reported in public area",
        "generated_description": description.strip() or f"A possible {issue.lower()} issue has been reported. Please inspect the location and take appropriate action.",
        "confidence": 0.72, "mode": "demo",
        "notice": "Demo analysis: configure GEMINI_API_KEY and connect a vision model for real image understanding."
    }

@app.post("/api/complaints")
async def create_complaint(
    title: str = Form(...), issue_type: str = Form(...), description: str = Form(...),
    severity: str = Form("Medium"), language: str = Form("en"),
    latitude: float | None = Form(None), longitude: float | None = Form(None),
    image: UploadFile | None = File(None)
):
    db = SessionLocal()
    try:
        image_path = None
        if image and image.filename:
            ext = Path(image.filename).suffix.lower()
            if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
                raise HTTPException(400, "Please upload JPG, PNG or WEBP image.")
            filename = f"{uuid.uuid4().hex}{ext}"
            destination = UPLOAD_DIR / filename
            with destination.open("wb") as buffer:
                shutil.copyfileobj(image.file, buffer)
            image_path = str(destination)
        ticket = "CIV-" + uuid.uuid4().hex[:8].upper()
        complaint = Complaint(
            ticket_id=ticket, title=title.strip(), issue_type=issue_type,
            description=description.strip(), severity=severity,
            department=department_for(issue_type), language=language,
            latitude=latitude, longitude=longitude, image_path=image_path
        )
        db.add(complaint); db.commit(); db.refresh(complaint)
        return serialize(complaint)
    finally:
        db.close()

@app.get("/api/complaints")
def list_complaints(status: str | None = None, issue_type: str | None = None):
    db = SessionLocal()
    try:
        query = db.query(Complaint)
        if status: query = query.filter(Complaint.status == status)
        if issue_type: query = query.filter(Complaint.issue_type == issue_type)
        return [serialize(c) for c in query.order_by(Complaint.created_at.desc()).all()]
    finally: db.close()

@app.get("/api/complaints/{ticket_id}")
def get_complaint(ticket_id: str):
    db = SessionLocal()
    try:
        c = db.query(Complaint).filter(Complaint.ticket_id == ticket_id.upper()).first()
        if not c: raise HTTPException(404, "Complaint not found")
        return serialize(c)
    finally: db.close()

class StatusUpdate(BaseModel):
    status: str

@app.patch("/api/complaints/{ticket_id}/status")
def update_status(ticket_id: str, payload: StatusUpdate):
    allowed = {"Submitted", "Under review", "Assigned", "In progress", "Resolved", "Rejected"}
    if payload.status not in allowed: raise HTTPException(400, "Invalid status")
    db = SessionLocal()
    try:
        c = db.query(Complaint).filter(Complaint.ticket_id == ticket_id.upper()).first()
        if not c: raise HTTPException(404, "Complaint not found")
        c.status = payload.status; c.updated_at = datetime.utcnow()
        db.commit(); db.refresh(c)
        return serialize(c)
    finally: db.close()

@app.get("/api/admin/stats")
def admin_stats():
    db = SessionLocal()
    try:
        total = db.query(func.count(Complaint.id)).scalar() or 0
        resolved = db.query(func.count(Complaint.id)).filter(Complaint.status == "Resolved").scalar() or 0
        pending = db.query(func.count(Complaint.id)).filter(Complaint.status != "Resolved").scalar() or 0
        high = db.query(func.count(Complaint.id)).filter(Complaint.severity == "High", Complaint.status != "Resolved").scalar() or 0
        by_type = db.query(Complaint.issue_type, func.count(Complaint.id)).group_by(Complaint.issue_type).all()
        return {"total": total, "resolved": resolved, "pending": pending, "high_priority": high,
                "by_type": [{"name": k, "count": v} for k, v in by_type]}
    finally: db.close()

@app.get("/uploads/{filename}")
def uploaded_file(filename: str):
    path = UPLOAD_DIR / Path(filename).name
    if not path.exists(): raise HTTPException(404, "Image not found")
    return FileResponse(path)

@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
