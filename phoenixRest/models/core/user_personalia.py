"""User personalia
Information about the user which they do not have to volunteer until they participate in the event.

May be deleted after interactivity
"""
from sqlalchemy import (
    Column,
    DateTime,
    Date,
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
from sqlalchemy import or_

from phoenixRest.models import Base

from datetime import datetime, date

import enum
import uuid

# For passwordless test user
import os

import logging
log = logging.getLogger(__name__)


class Gender(enum.Enum):
    male = 1
    female = 2


def calculate_age(dob):
    today = date.today()
    years = today.year - dob.year
    if today.month < dob.month or (today.month == dob.month and today.day < dob.day):
        years -= 1
    return years


class UserPersonalia(Base):
    __tablename__ = "user_personalia"
    user_uuid = Column(UUID(as_uuid=True), ForeignKey("user.uuid"), primary_key=True, default=uuid.uuid4, unique=True, nullable=False)
    user = relationship("User", back_populates="user_personalia", uselist=False)

    firstname = Column(Text, nullable=False)
    lastname = Column(Text, nullable=False)

    birthdate = Column(Date, nullable=False)
    gender = Column(Enum(Gender), nullable=False)

    phone = Column(Text, nullable=False)
    guardian_phone = Column(Text, nullable=True)

    created = Column(DateTime, nullable=False, default=datetime.now)
    modified= Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)

    def __init__(self, user: "User", firstname: str, lastname: str, birthdate: date, gender: Gender, phone: str):
        self.user = user

        self.firstname = firstname
        self.lastname = lastname

        self.birthdate = birthdate
        self.gender = gender

        self.phone = phone


    def __json__(self, request):
        return {
            'user_uuid': str(self.user_uuid),

            'firstname': self.firstname,
            'lastname': self.lastname,

            'birthdate': self.birthdate.isoformat(),
            'gender': self.gender.name,

            'phone': self.phone,
            'guardian_phone': self.guardian_phone,

            'created': self.created.timestamp(),
            'modified': self.modified.timestamp(),
        }
    
    
    def get_age(self):
        return calculate_age(self.birthdate)
