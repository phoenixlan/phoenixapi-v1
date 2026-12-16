from phoenixRest.models.core.user import User
from phoenixRest.models.core.activation_code import ActivationCode

from phoenixRest.models.core.email_login_challenge import EmailLoginChallenge

import re
from uuid import UUID

def test_activate_user_by_code(testapp, db, admin_user):
    """Tests that users can self-service activate themselves by e-mail link"""
    # Test that the site handles an invalid request
    fetchedUser = testapp.get('/user/activate', headers=dict({
    }), status=400)

    # Test that the site handles a code that doesn't exist
    fetchedUser = testapp.get('/user/activate?code=foobar', headers=dict({
    }), status=404)

    # Give an user a registration code
    user = admin_user
    assert user is not None
    # The client ID must exist in paste_pytest.ini
    user.activation_code = ActivationCode(user, "phoenix-crew-test")
    db.add(user.activation_code)
    
    resp = testapp.get(f'/user/activate?code={user.activation_code.code}', headers=dict({
    }), status=200)

def request_email_challenge(testapp, db, sent_emails, email, headers=None):
    result = testapp.post_json('/user/email_challenge', {
        'email': email,
    }, headers=headers, status=200).json_body

    challenge_uuid = UUID(result['uuid'])
    challenge = db.query(EmailLoginChallenge).filter_by(uuid=challenge_uuid).one()
    assert challenge.email == email
    assert 'code' not in result
    assert len(sent_emails) == 1
    assert sent_emails[0]['to'] == email
    match = re.search(r'<h1>([0-9]{7})</h1>', sent_emails[0]['body'])
    assert match is not None
    code = match.group(1)
    assert code == challenge.code
    return challenge_uuid, code


def test_email_challenge_approved_origin(app, testapp, db, sent_emails, monkeypatch):
    monkeypatch.setitem(app.registry.settings, 'email_challenge_valid_origins',
                        'https://crew.example.com,https://tickets.example.com')

    request_email_challenge(
        testapp, db, sent_emails, 'approved-origin@example.com',
        headers={'Origin': 'https://tickets.example.com'}
    )


def test_email_challenge_denied_origin(app, testapp, db, sent_emails, monkeypatch):
    monkeypatch.setitem(app.registry.settings, 'email_challenge_valid_origins',
                        'https://crew.example.com,https://tickets.example.com')
    email = 'denied-origin@example.com'

    result = testapp.post_json('/user/email_challenge', {
        'email': email,
    }, headers={'Origin': 'https://unapproved.example.com'}, status=400)

    assert result.json_body == {'error': 'Illegal origin for e-mail challenge'}
    assert db.query(EmailLoginChallenge).filter_by(email=email).count() == 0
    assert sent_emails == []


def test_email_challenge_new_user(testapp, db, sent_emails):
    email = 'new-email-login@example.com'
    assert db.query(User).filter_by(email=email).first() is None
    challenge_uuid, code = request_email_challenge(testapp, db, sent_emails, email)
    assert db.query(User).filter_by(email=email).first() is None
    url = f'/email_challenge/{challenge_uuid}/respond'

    result = testapp.post_json(url, {
        'code': code,
        'accepted_tos': False,
    }, status=400).json_body
    assert result['tos_required'] is True
    assert 'code' not in result
    assert db.query(User).filter_by(email=email).first() is None
    assert db.query(EmailLoginChallenge).filter_by(uuid=challenge_uuid).count() == 1

    result = testapp.post_json(url, {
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

    testapp.post_json(url, {
        'code': code,
        'accepted_tos': True,
    }, status=404)


def test_email_challenge_returning_user(testapp, db, sent_emails, adam_user):
    user_count = db.query(User).count()
    challenge_uuid, code = request_email_challenge(
        testapp, db, sent_emails, adam_user.email
    )

    result = testapp.post_json(f'/email_challenge/{challenge_uuid}/respond', {
        'code': code,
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
