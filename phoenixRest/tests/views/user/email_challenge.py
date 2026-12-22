import re
from uuid import UUID

from phoenixRest.models.core.user import User
from phoenixRest.models.core.email_login_challenge import EmailLoginChallenge


def test_email_challenge_approved_origin(app, testapp, db, sent_emails, monkeypatch):
    """Ensures an approved origin can request an emailed code without creating a user."""
    monkeypatch.setitem(app.registry.settings, 'email_challenge_valid_origins',
                        'https://crew.example.com,https://tickets.example.com')
    email = 'approved-origin@example.com'

    result = testapp.post_json('/user/email_challenge', {
        'email': email,
    }, headers={'Origin': 'https://tickets.example.com'}, status=200).json_body

    challenge = db.query(EmailLoginChallenge).filter_by(uuid=UUID(result['uuid'])).one()
    assert challenge.email == email
    assert db.query(User).filter_by(email=email).first() is None

    # Is the code delivered only by email, rather than exposed in the response?
    assert 'code' not in result
    assert len(sent_emails) == 1
    assert sent_emails[0]['to'] == email

    match = re.search(r'<h1>([0-9]{7})</h1>', sent_emails[0]['body'])
    assert match is not None
    assert match.group(1) == challenge.code


def test_email_challenge_denied_origin(app, testapp, db, sent_emails, monkeypatch):
    """Ensures an unapproved origin cannot create or send an email challenge."""
    monkeypatch.setitem(app.registry.settings, 'email_challenge_valid_origins',
                        'https://crew.example.com,https://tickets.example.com')
    email = 'denied-origin@example.com'

    result = testapp.post_json('/user/email_challenge', {
        'email': email,
    }, headers={'Origin': 'https://unapproved.example.com'}, status=400)

    assert result.json_body == {'error': 'Illegal origin for e-mail challenge'}
    assert db.query(EmailLoginChallenge).filter_by(email=email).count() == 0
    assert sent_emails == []


def test_email_challenge_new_user_requires_terms(testapp, db, sent_emails):
    """Ensures a new user must accept the terms before a challenge can be consumed."""
    email = 'new-email-login@example.com'
    challenge_result = testapp.post_json('/user/email_challenge', {
        'email': email,
    }, status=200).json_body
    challenge_uuid = UUID(challenge_result['uuid'])
    challenge = db.query(EmailLoginChallenge).filter_by(uuid=challenge_uuid).one()

    result = testapp.post_json(f'/email_challenge/{challenge_uuid}/respond', {
        'code': challenge.code,
        'accepted_tos': False,
    }, status=400).json_body

    assert result['tos_required'] is True
    assert 'code' not in result
    assert db.query(User).filter_by(email=email).first() is None
    assert db.query(EmailLoginChallenge).filter_by(uuid=challenge_uuid).count() == 1


def test_email_challenge_new_user(testapp, db, sent_emails):
    """Ensures accepting terms after a prompt signs a new user in without a password."""
    email = 'new-email-login@example.com'
    challenge_result = testapp.post_json('/user/email_challenge', {
        'email': email,
    }, status=200).json_body
    challenge_uuid = UUID(challenge_result['uuid'])
    assert 'code' not in challenge_result
    assert len(sent_emails) == 1
    assert sent_emails[0]['to'] == email

    match = re.search(r'<h1>([0-9]{7})</h1>', sent_emails[0]['body'])
    assert match is not None

    code = match.group(1)
    testapp.post_json(f'/email_challenge/{challenge_uuid}/respond', {
        'code': code,
        'accepted_tos': False,
    }, status=400)

    result = testapp.post_json(f'/email_challenge/{challenge_uuid}/respond', {
        'code': code,
        'accepted_tos': True,
    }, status=200).json_body

    user = db.query(User).filter_by(email=email).one()
    assert user.password is None
    assert db.query(EmailLoginChallenge).filter_by(uuid=challenge_uuid).first() is None

    tokens = testapp.post('/oauth/token', {
        'grant_type': 'authorization_code',
        'code': result['code'],
    }, status=200).json_body
    assert tokens['access_token']
    assert tokens['refresh_token']

    current_user = testapp.get_user(tokens['access_token'])
    assert current_user['uuid'] == str(user.uuid)
    assert current_user['email'] == email


def test_email_challenge_cannot_be_reused(testapp, db, sent_emails):
    """Ensures a successfully consumed email challenge cannot be used again."""
    challenge_result = testapp.post_json('/user/email_challenge', {
        'email': 'new-email-login@example.com',
    }, status=200).json_body
    challenge_uuid = UUID(challenge_result['uuid'])
    challenge = db.query(EmailLoginChallenge).filter_by(uuid=challenge_uuid).one()
    url = f'/email_challenge/{challenge_uuid}/respond'
    response = {'code': challenge.code, 'accepted_tos': True}
    testapp.post_json(url, response, status=200)

    testapp.post_json(url, response, status=404)


def test_email_challenge_returning_user(testapp, db, sent_emails, adam_user):
    """Ensures returning users sign in without accepting terms or creating another user."""
    user_count = db.query(User).count()
    challenge_result = testapp.post_json('/user/email_challenge', {
        'email': adam_user.email,
    }, status=200).json_body
    challenge_uuid = UUID(challenge_result['uuid'])
    assert 'code' not in challenge_result
    assert len(sent_emails) == 1
    assert sent_emails[0]['to'] == adam_user.email

    match = re.search(r'<h1>([0-9]{7})</h1>', sent_emails[0]['body'])
    assert match is not None

    result = testapp.post_json(f'/email_challenge/{challenge_uuid}/respond', {
        'code': match.group(1),
        'accepted_tos': False,
    }, status=200).json_body

    assert 'tos_required' not in result
    assert db.query(User).count() == user_count
    assert db.query(EmailLoginChallenge).filter_by(uuid=challenge_uuid).first() is None

    tokens = testapp.post('/oauth/token', {
        'grant_type': 'authorization_code',
        'code': result['code'],
    }, status=200).json_body
    assert tokens['access_token']
    assert tokens['refresh_token']

    current_user = testapp.get_user(tokens['access_token'])
    assert current_user['uuid'] == str(adam_user.uuid)
    assert current_user['email'] == adam_user.email
