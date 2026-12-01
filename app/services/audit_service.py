from sqlalchemy.orm import Session
from sqlalchemy.sql import select

from app.models.audit import AuditLog


class AuditService:
    def __init__(self, db: Session):
        self.db = db

    def list_logs(self, limit: int = 50, offset: int = 0) -> list[AuditLog]:
        query = (
            select(AuditLog)
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.db.execute(query).scalars().all())
