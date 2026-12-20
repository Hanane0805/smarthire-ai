"""Routes internes pour les intégrations et webhooks système (ex: n8n)."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.database import get_db
from app.models.notification import Notification

router = APIRouter()


class NotificationCreate(BaseModel):
    analyse_id: int
    canal: str = "email"
    statut: str = "envoye"
    message_id: str | None = None


@router.post("/notifications", status_code=201)
def journaliser_notification(payload: NotificationCreate, db: Session = Depends(get_db)):
    """Enregistre le statut d'une notification déclenchée par n8n."""
    notif = Notification(
        analyse_id=payload.analyse_id,
        canal=payload.canal,
        statut=payload.statut,
        message_id=payload.message_id,
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    return {"status": "ok", "id": notif.id}
