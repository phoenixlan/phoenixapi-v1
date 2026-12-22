from pyramid.view import view_config, view_defaults
from pyramid.httpexceptions import (
    HTTPForbidden,
    HTTPNotFound,
    HTTPTooManyRequests
)
from pyramid.authorization import Authenticated, Everyone, Deny, Allow

from phoenixRest.models.core.email_login_challenge import EmailLoginChallenge
from phoenixRest.models.crew.position_mapping import PositionMapping
from phoenixRest.models.core.user import User
from phoenixRest.models.core.user_consent import UserConsent, ConsentType
from phoenixRest.models.core.oauth.oauthCode import OauthCode

from phoenixRest.utils import validate
from phoenixRest.utils.ratelimit import RATE_LIMITED_MESSAGE, rate_limit

from phoenixRest.mappers.position import map_position_with_position_mappings

from phoenixRest.roles import ADMIN, BRAND_ADMIN, HR_ADMIN

import hashlib

import logging
log = logging.getLogger(__name__)


class EmailChallengeInstanceResource(object):
    def __acl__(self):

        return [
            (Allow, Everyone, 'respond_challenge'),
        ]

    def __init__(self, request, uuid):
        self.request = request
        if rate_limit(request, 'email_challenge_lookup', expiry=60):
            raise HTTPTooManyRequests(json_body={'error': RATE_LIMITED_MESSAGE})

        self.emailChallenge = request.db.query(EmailLoginChallenge).filter(EmailLoginChallenge.uuid == uuid).first()

        if self.emailChallenge is None:
            raise HTTPNotFound("Position not found")

@view_config(context=EmailChallengeInstanceResource, name='respond', request_method='POST', renderer='json', permission='respond_challenge')
@validate(json_body={'code': str, 'accepted_tos': bool})
def respond_challenge(context, request):
    if rate_limit(request, 'email_challenge_respond', expiry=600):
        request.response.status = 429
        return {'error': RATE_LIMITED_MESSAGE}

    if context.emailChallenge.expired():
        request.response.status = 400
        return {
            'error': "Challenge has expired, please try again"
        }

    # First check if the code is correct
    # Constant time compare
    user_supplied = hashlib.sha256(request.json_body["code"].encode("utf-8")).hexdigest()
    challenge_code= hashlib.sha256(context.emailChallenge.code.encode("utf-8")).hexdigest()

    if user_supplied != challenge_code:
        request.response.status = 400
        return {
            'error': "Invalid code"
        }

    # Check if the email is bound to a user. If it isn't, TOS needs to be accepted.
    user = request.db.query(User).filter(User.email == context.emailChallenge.email.lower()).first()

    if user is None:
        # Register new user
        if not request.json_body["accepted_tos"]:
            request.response.status = 400
            return {
                'error': "Please accept the terms of service",
                "tos_required": True
            }
        # TODO: need to figure out how to deal with multitenancy here
        # if type(request.json_body.get('event_notice_consent')) != bool:
        #     request.response.status = 400
        #     return {'error': 'event_notice_consent must be a boolean'}

        user = User(context.emailChallenge.email)
        request.db.add(user)
        # TODO: need to figure out how to deal with multitenancy here
        # if request.json_body['event_notice_consent']:
        #     request.db.add(UserConsent(user, ConsentType.event_notification, 'first_login'))

    # Success: Hand out oauth code
    code = OauthCode(user)
    request.db.add(code)
    request.db.delete(context.emailChallenge)

    return {
        'code': code.code
    }
