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


def test_crew_member_personalia(
        testapp, testcrew, greg_user, jeff_user, crew_user_without_personalia):
    token, _ = testapp.auth_get_tokens(greg_user.email, 'sixcharacters')
    headers = {'Authorization': 'Bearer ' + token}
    crew = testapp.get('/crew/%s' % testcrew.uuid, headers=headers, status=200).json_body
    users = {
        mapping['user']['uuid']: mapping['user']
        for position in crew['positions']
        for mapping in position['position_mappings']
    }

    for user in [jeff_user, crew_user_without_personalia]:
        serialized = users[str(user.uuid)]
        assert set(serialized) == {'uuid', 'avatar_urls', 'personalia'}
        if user.user_personalia is None:
            assert serialized['personalia'] is None
        else:
            assert serialized['personalia'] == {
                'firstname': user.user_personalia.firstname,
                'lastname': user.user_personalia.lastname,
            }

    testapp.get('/user/%s/personalia' % jeff_user.uuid, headers=headers, status=403)
