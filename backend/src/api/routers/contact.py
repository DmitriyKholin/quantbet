# src/api/routers/contact.py
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from src.api.deps import get_db
from src.db.models import ContactRequest
from src.schemas.api_schemas import ContactRequestCreate, ContactRequestResponse

router = APIRouter(prefix="/contact", tags=["Contact"])

@router.post("", response_model=ContactRequestResponse)
def submit_contact_form(req: ContactRequestCreate, db: Session = Depends(get_db)):
    new_request = ContactRequest(
        name=req.name,
        email=req.email,
        message=req.message,
        status="new"
    )
    db.add(new_request)
    db.commit()
    return {"status": "success", "message": "Your message has been received."}