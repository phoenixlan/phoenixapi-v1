# Test listing crews, and make sure it works as intended both logged in as admin and not logged in
def test_get_crews(testapp, db, testcrew, admin_user):
    res = testapp.get('/crew', status=200)
    assert len(res.json_body) > 0

    # Since the request is unauthenticated, make sure no inactive crews are visible
    hidden_crews = list(filter(lambda entry: entry['active'] == False, res.json_body))

    assert len(hidden_crews) == 0

    testcrew.active = False
    db.flush()

    # Log in as the test user
    token, refresh = testapp.auth_get_tokens(admin_user.email, 'sixcharacters')
    res = testapp.get('/crew', headers=dict({
        "Authorization": "Bearer " + token
        }), status=200)
    assert len(res.json_body) > 0

    # Make sure a hidden crew is visible now
    hidden_crews = list(filter(lambda entry: entry['active'] == False, res.json_body))

    assert len(hidden_crews) > 0


def test_get_crew_from_list_as_admin_and_member(
        testapp, testcrew, admin_user, brand_admin_user, greg_user):
    for user in [admin_user, brand_admin_user, greg_user]:
        token, refresh = testapp.auth_get_tokens(user.email, 'sixcharacters')
        headers = {
            "Authorization": "Bearer " + token
        }

        crews = testapp.get('/crew', headers=headers, status=200).json_body
        listed_crew = next(
            crew for crew in crews if crew['uuid'] == str(testcrew.uuid)
        )

        crew = testapp.get(
            '/crew/%s' % listed_crew['uuid'], headers=headers, status=200
        ).json_body
        assert crew['uuid'] == listed_crew['uuid']


def test_crew_member_personalia(testapp, testcrew, greg_user, jeff_user):
    """Ensures crew listings expose only a member's name and public user fields."""
    token, _ = testapp.auth_get_tokens(greg_user.email, 'sixcharacters')
    headers = {'Authorization': 'Bearer ' + token}

    crew = testapp.get('/crew/%s' % testcrew.uuid, headers=headers, status=200).json_body

    users = {
        mapping['user']['uuid']: mapping['user']
        for position in crew['positions']
        for mapping in position['position_mappings']
    }
    serialized = users[str(jeff_user.uuid)]
    assert set(serialized) == {'uuid', 'avatar_urls', 'personalia'}
    assert serialized['personalia'] == {
        'firstname': jeff_user.user_personalia.firstname,
        'lastname': jeff_user.user_personalia.lastname,
    }


def test_crew_member_without_personalia(
        testapp, testcrew, greg_user, crew_user_without_personalia):
    """Ensures crew listings represent missing member personalia as null."""
    token, _ = testapp.auth_get_tokens(greg_user.email, 'sixcharacters')
    headers = {'Authorization': 'Bearer ' + token}

    crew = testapp.get('/crew/%s' % testcrew.uuid, headers=headers, status=200).json_body

    users = {
        mapping['user']['uuid']: mapping['user']
        for position in crew['positions']
        for mapping in position['position_mappings']
    }
    serialized = users[str(crew_user_without_personalia.uuid)]
    assert set(serialized) == {'uuid', 'avatar_urls', 'personalia'}
    assert serialized['personalia'] is None


def test_crew_member_cannot_read_another_members_personalia(testapp, greg_user, jeff_user):
    """Ensures crew membership does not grant access to another member's full personalia."""
    token, _ = testapp.auth_get_tokens(greg_user.email, 'sixcharacters')

    testapp.get('/user/%s/personalia' % jeff_user.uuid,
                headers={'Authorization': 'Bearer ' + token}, status=403)
