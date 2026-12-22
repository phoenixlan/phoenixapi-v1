from datetime import datetime, timedelta, date
import time

def test_search_users_returns_matching_user(
        testapp, admin_user, jeff_user):
    """Ensures user search returns matching users with their personalia."""
    token, refresh = testapp.auth_get_tokens(
        admin_user.email, 'sixcharacters'
    )

    users = testapp.get(
        '/user/search',
        params={'query': jeff_user.email},
        headers={'Authorization': "Bearer " + token},
        status=200
    ).json_body

    assert [user['uuid'] for user in users] == [str(jeff_user.uuid)]
    assert users[0]['email'] == jeff_user.email

    personalia = users[0]['personalia']
    assert personalia['firstname'] == jeff_user.user_personalia.firstname
    assert personalia['lastname'] == jeff_user.user_personalia.lastname
    assert personalia['birthdate'] == jeff_user.user_personalia.birthdate.isoformat()
    assert personalia['gender'] == jeff_user.user_personalia.gender.name
    assert personalia['phone'] == jeff_user.user_personalia.phone

def test_search_users_finds_user_without_personalia(
        testapp, admin_user, user_without_personalia):
    """Ensures user search includes matching users whose personalia is missing."""
    token, refresh = testapp.auth_get_tokens(
        admin_user.email, 'sixcharacters'
    )

    users = testapp.get(
        '/user/search',
        params={'query': user_without_personalia.email},
        headers={'Authorization': "Bearer " + token},
        status=200
    ).json_body

    assert len(users) == 1
    assert users[0]['uuid'] == str(user_without_personalia.uuid)
    assert users[0]['personalia'] is None

def test_search_users_case_insensitivity(
        testapp, admin_user, jeff_user):
    """Ensures user search matches first and last names regardless of case."""
    token, refresh = testapp.auth_get_tokens(
        admin_user.email, 'sixcharacters'
    )

    users = testapp.get(
        '/user/search',
        params={'query': jeff_user.user_personalia.firstname.lower()},
        headers={'Authorization': "Bearer " + token},
        status=200
    ).json_body

    assert [user['uuid'] for user in users] == [str(jeff_user.uuid)]

    users = testapp.get(
        '/user/search',
        params={'query': jeff_user.user_personalia.firstname.upper()},
        headers={'Authorization': "Bearer " + token},
        status=200
    ).json_body

    assert [user['uuid'] for user in users] == [str(jeff_user.uuid)]

    users = testapp.get(
        '/user/search',
        params={'query': jeff_user.user_personalia.lastname.lower()},
        headers={'Authorization': "Bearer " + token},
        status=200
    ).json_body

    assert [user['uuid'] for user in users] == [str(jeff_user.uuid)]

    users = testapp.get(
        '/user/search',
        params={'query': jeff_user.user_personalia.lastname.upper()},
        headers={'Authorization': "Bearer " + token},
        status=200
    ).json_body

    assert [user['uuid'] for user in users] == [str(jeff_user.uuid)]

def test_search_users_validates_query(testapp, admin_user):
    token, refresh = testapp.auth_get_tokens(
        admin_user.email, 'sixcharacters'
    )
    headers = {'Authorization': "Bearer " + token}

    response = testapp.get(
        '/user/search', headers=headers, status=400
    )
    assert response.json_body['error'] == 'Missing query'

    response = testapp.get(
        '/user/search',
        params={'query': admin_user.email[:3]},
        headers=headers,
        status=400
    )
    assert response.json_body['error'] == 'Query must be at least 4 characters'


def test_search_users_rejects_permissionless_user(
        testapp, admin_user, jeff_user):
    token, refresh = testapp.auth_get_tokens(
        jeff_user.email, 'sixcharacters'
    )

    testapp.get(
        '/user/search',
        params={'query': admin_user.email},
        headers={'Authorization': "Bearer " + token},
        status=403
    )

def test_get_user(testapp, admin_user, jeff_user):
    token, refresh = testapp.auth_get_tokens(admin_user.email, 'sixcharacters')
    permissionless_token, refresh = testapp.auth_get_tokens(jeff_user.email, 'sixcharacters')

    # Get the UUID for the current user
    currentUser = testapp.get('/user/current', headers=dict({
        "Authorization": "Bearer " + token
        }), status=200).json_body

    # Get some info about the current user
    fetchedUser = testapp.get('/user/%s' % currentUser['uuid'], headers=dict({
        "Authorization": "Bearer " + token
        }), status=200).json_body

    # Permissionless people shouldn't be able to query this
    fetchedUser = testapp.get('/user/%s' % currentUser['uuid'], headers=dict({
        "Authorization": "Bearer " + permissionless_token 
        }), status=403)

def test_permissionless_user_fetch_applications(testapp, admin_user, jeff_user):
    token, refresh = testapp.auth_get_tokens(admin_user.email, 'sixcharacters')
    permissionless_token, refresh = testapp.auth_get_tokens(jeff_user.email, 'sixcharacters')

    user = testapp.get_user(token)

    # Should be able to get your own applications
    testapp.get('/user/%s/applications' % user['uuid'], headers=dict({
        "Authorization": "Bearer " + token
    }), status=200)

    testapp.get('/user/%s/applications' % user['uuid'], headers=dict({
        "Authorization": "Bearer " + permissionless_token
    }), status=403)

    testapp.get('/user/%s/applications' % user['uuid'], status=403)

def test_modify_user(testapp, admin_user, jeff_user, adam_user):
    
    # Test coverage:
    #    Title                  Active  Description
    #  * Functionality check:   [X]     Test functionality. Test that a user are able to modify the user.
    #  * Security check:        [X]     Test permissions. Test that admins can modify and regular users are denied.
    #  * Dependency check:      [X]     Test dependencies programmed in views/, ex. no empty fields.

    # Login with test accounts with admin privileges and no rights
    privileged_token, refresh = testapp.auth_get_tokens(admin_user.email, 'sixcharacters')
    unprivileged_token, refresh = testapp.auth_get_tokens(jeff_user.email, 'sixcharacters')
    primary_testuser_token, refresh = testapp.auth_get_tokens(adam_user.email, 'sixcharacters')
    secondary_testuser_token, refresh = testapp.auth_get_tokens(jeff_user.email, 'sixcharacters')

    # Get a user to test against
    testuser = testapp.get_user(primary_testuser_token)
    primary_testuser_uuid = testuser['uuid']

    # Get a secondary user to test against
    seconadry_testuser = testapp.get_user(secondary_testuser_token)
    seconadry_testuser_email = seconadry_testuser['email']

    ### Test to modify user information (Functionality and security test)
    # Attempt to modify a user as an admin (Expects 200)
    privileged_modify = testapp.patch_json('/user/' + primary_testuser_uuid, dict({
        'uuid': primary_testuser_uuid,
        'email': "adam.modified@example.com",
    }), headers=dict({
        "Authorization": "Bearer " + privileged_token
    }), status=200)

    modified_user = testapp.get('/user/' + primary_testuser_uuid, headers=dict({
        "Authorization": "Bearer " + privileged_token
    }), status=200).json_body
    assert modified_user['email'] == "adam.modified@example.com"

    # Personalia fields belong to the personalia endpoint (Expects 400)
    testapp.patch_json('/user/' + primary_testuser_uuid, dict({
        'uuid': primary_testuser_uuid,
        'phone': "12345678",
    }), headers=dict({
        "Authorization": "Bearer " + privileged_token
    }), status=400)

    # Attempt to modify a user as a regular user (Expects 403)
    unprivileged_modify = testapp.patch_json('/user/' + primary_testuser_uuid, dict({
        'uuid': primary_testuser_uuid,
        'email': "adam.modified@example.com",
    }), headers=dict({
        "Authorization": "Bearer " + unprivileged_token
    }), status=403)

    ### Test to modify user information with invalid data (Dependency test)
    # Attempt to set empty fields
    dependency_email_empty = testapp.patch_json('/user/' + primary_testuser_uuid, dict({
        'uuid': primary_testuser_uuid,
        'email': "",
    }), headers=dict({
        "Authorization": "Bearer " + privileged_token
    }), status=400)

    # Attempt to set email and phone which is already taken by a secondary user.
    dependency_email_alreadytaken = testapp.patch_json('/user/' + primary_testuser_uuid, dict({
        'uuid': primary_testuser_uuid,
        'email': seconadry_testuser_email,
    }), headers=dict({
        "Authorization": "Bearer " + privileged_token
    }), status=400)

def test_forgot_password_case_insensitive(testapp, admin_user):
    # Forgot password should work regardless of email case
    # Lowercase (normal)
    testapp.post_json('/user/forgot', dict({
        'login': admin_user.email.lower(),
        'client_id': 'phoenix-crew-test'
    }), status=200)

    # Uppercase
    testapp.post_json('/user/forgot', dict({
        'login': admin_user.email.upper(),
        'client_id': 'phoenix-crew-test'
    }), status=200)

    # Mixed case
    testapp.post_json('/user/forgot', dict({
        'login': admin_user.email.title(),
        'client_id': 'phoenix-crew-test'
    }), status=200)

def test_forgot_password_trims_whitespace(testapp, admin_user):
    # Forgot password should trim leading/trailing whitespace from email
    testapp.post_json('/user/forgot', dict({
        'login': '  %s  ' % admin_user.email,
        'client_id': 'phoenix-crew-test'
    }), status=200)

    testapp.post_json('/user/forgot', dict({
        'login': ' %s ' % admin_user.email.upper(),
        'client_id': 'phoenix-crew-test'
    }), status=200)
