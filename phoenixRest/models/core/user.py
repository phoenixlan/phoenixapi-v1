"""User"""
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
from phoenixRest.mappers.user_personalia import map_personalia_name
from phoenixRest.models.core.user_personalia import Gender

from datetime import datetime, date

import enum
import uuid

# For passwordless test user
import os

# For hashing
from passlib.hash import argon2

import logging
log = logging.getLogger(__name__)

MIN_PASSWORD_LENGTH = 6

# Stores what "secret" ticket types a user has access to
EventTicketTypeMappingActivations = Table('user_event_ticket_type_activations', Base.metadata, 
    Column('user_uuid', UUID(as_uuid=True), ForeignKey('user.uuid')),
    Column('event_ticket_type_mapping_uuid', UUID(as_uuid=True), ForeignKey('event_ticket_type_mapping.uuid'))
)

class User(Base):
    __tablename__ = "user"
    uuid = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, unique=True, nullable=False)
    
    email = Column(Text, unique=True, nullable=False)

    tos_level = Column(Integer, nullable=False, default=0)

    password = Column(Text, nullable=True)
    password_type = Column(Integer, nullable=False, default=0)

    position_mappings = relationship("PositionMapping", back_populates="user")

    created = Column(DateTime, nullable=False)

    avatar = relationship("Avatar", uselist=False, back_populates="user")

    membership_personalia = relationship("MembershipPersonalia", uselist=False, back_populates="user")
    user_personalia = relationship("UserPersonalia", uselist=False, back_populates="user")

    owned_tickets = relationship("Ticket", back_populates="owner", foreign_keys="[Ticket.owner_uuid]")
    purchased_tickets = relationship("Ticket", back_populates="buyer", foreign_keys="[Ticket.buyer_uuid]")
    seatable_tickets = relationship("Ticket", back_populates="seater", foreign_keys="[Ticket.seater_uuid]")

    discord_mapping = relationship("DiscordMapping", uselist=False, back_populates="user")

    consents = relationship("UserConsent", back_populates="user")

    event_ticket_type_activations = relationship("EventTicketTypeMapping", secondary=EventTicketTypeMappingActivations)

    def __init__(self, email: str):
        self.email = email

        self.password_type = 1

        self.created = datetime.now()

    def get_avatar_urls(self, request):
        if self.avatar is None:
            api_root = request.registry.settings['api.root']
            filename = "default.png"

            if self.user_personalia is not None:
                filename = "default_child.png"
                if self.user_personalia.get_age() >= 16:
                    if self.user_personalia.gender == Gender.male:
                        filename = "default_gutt.png"
                    else:
                        filename = "default_jente.png"
            avatar_url = "%s/static/default_avatars/%s" % (api_root, filename)
            return {
                'sd': avatar_url,
                'hd': avatar_url,
                'thumb': avatar_url
            }
        else:
            return self.avatar.__json__(request)['urls']

    def __json__(self, request):
        return {
            'uuid': str(self.uuid),
            'personalia': map_personalia_name(self.user_personalia),

            'avatar_urls': self.get_avatar_urls(request)
        }

    def _verify_type1(self, password):
        return argon2.verify(password, self.password)

    def _verify_type2(self, password):
        if "DEBUG" not in os.environ:
            log.error("Tried to authenticate a passwordless user in prod")
            return False
        
        log.warning("Authenticating a passwordless user!")
        return len(password) > 6

    def verify_password(self, password):
        if self.password is None:
            log.warning("User {self.uuid} tried to verify password - but no password is set")
            return False

        if self.password_type == 0:
            raise RuntimeError("Legacy SHA-256 password hashes are no longer supported")
        elif self.password_type == 1:
            # New password type
            return self._verify_type1(password)
        elif self.password_type == 2:
            # Local development
            return self._verify_type2(password)
        else:
            log.warn("Invalid password type")
            return False
    
    def set_password(self, new_password):
        log.warn("Reset password for user %s" % self.uuid)
        self.password_type = 1
        self.password = argon2.hash(new_password)

