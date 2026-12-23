from pyramid.view import view_config, view_defaults
from pyramid.httpexceptions import (
    HTTPForbidden,
)
from pyramid.authorization import Authenticated, Everyone, Deny, Allow

from phoenixRest.models.crew.position import Position

from phoenixRest.resource import resource

from phoenixRest.roles import ADMIN

from phoenixRest.models.crew.team import Team
from phoenixRest.models.crew.crew import Crew
from phoenixRest.models.core.event_brand import EventBrand

from phoenixRest.views.email_challenge.instance import EmailChallengeInstanceResource

from phoenixRest.utils import validate

import logging
log = logging.getLogger(__name__)


@resource(name='email_challenge')
class EmailChallengeResource(object):
    __acl__ = [
    ]
    def __init__(self, request):
        self.request = request

    def __getitem__(self, key):
        node = EmailChallengeInstanceResource(self.request, key)
        node.__parent__ = self
        node.__name__ = key
        return node
