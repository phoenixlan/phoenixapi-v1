from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    UniqueConstraint,
    Text,
    Integer,
    Boolean,
    Enum,
    Table
)
from sqlalchemy.dialects.postgresql import UUID

from sqlalchemy.orm import relationship

from phoenixRest.models import Base
from phoenixRest.models.core.user import User

from phoenixRest.utils import emailChallengeCode

from datetime import datetime, timedelta
import uuid

CHALLENGE_VALIDITY_MINUTES = 10

class EmailLoginChallenge(Base):
    __tablename__ = "email_login_challenge"
    uuid = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, unique=True, nullable=False)

    code = Column(Text, nullable=False)
    email= Column(Text, nullable=False)

    created = Column(DateTime, nullable=False)

    def __init__(self, email: str):
        self.email = email
        self.code = emailChallengeCode(7)

        self.created = datetime.now()

    def expired(self):
        return datetime.now() > self.created + timedelta(minutes=CHALLENGE_VALIDITY_MINUTES)
    
    def __json__(self, request):
        return {
            'uuid': str(self.uuid),
            'created': int(self.created.timestamp())
        }
