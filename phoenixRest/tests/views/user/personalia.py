from phoenixRest.models.core.membership_personalia import MembershipPersonalia
from phoenixRest.models.core.user_personalia import Gender, UserPersonalia

from datetime import date

def test_personalia_flow(testapp, db, jeff_user):
    """Test the flow from no personalia -> personalia"""
    token, _ = testapp.auth_get_tokens(jeff_user.email, "sixcharacters")

    # There should be no personalia to begin with
    testapp.get(f'/user/{jeff_user.uuid}/membership_personalia', headers=dict({
        "Authorization": "Bearer " + token
    }), status=404)

    # Now set the personalia
    testapp.put_json(f'/user/{jeff_user.uuid}/membership_personalia', dict({
        "address": "foo st.",
        "postal_code": "13",
    }), headers=dict({
        "Authorization": "Bearer " + token
    }), status=200)

    testapp.get(f'/user/{jeff_user.uuid}/membership_personalia', headers=dict({
        "Authorization": "Bearer " + token
    }), status=200)


def test_admin_access(testapp, db, jeff_user, admin_user):
    """Admins can also access an users personalia"""
    token, _ = testapp.auth_get_tokens(admin_user.email, "sixcharacters")
    jeff_token, _ = testapp.auth_get_tokens(jeff_user.email, "sixcharacters")

    # Need to set personalia first
    testapp.put_json(f'/user/{jeff_user.uuid}/membership_personalia', dict({
        "address": "foo st.",
        "postal_code": "13",
    }), headers=dict({
        "Authorization": "Bearer " + jeff_token
    }), status=200)

    testapp.get(f'/user/{jeff_user.uuid}/membership_personalia', headers=dict({
        "Authorization": "Bearer " + token
    }), status=200)

def test_nobody_access(testapp, db, jeff_user, greg_user):
    """Random other person cannot access an users personalia"""
    token, _ = testapp.auth_get_tokens(greg_user.email, "sixcharacters")

    testapp.get(f'/user/{jeff_user.uuid}/membership_personalia', headers=dict({
        "Authorization": "Bearer " + token
    }), status=403)


def test_create_user_personalia(testapp, db, user_without_personalia):
    user = user_without_personalia
    token, _ = testapp.auth_get_tokens(user.email, 'sixcharacters')
    headers = {'Authorization': 'Bearer ' + token}
    url = f'/user/{user.uuid}/personalia'
    assert user.user_personalia is None
    testapp.get(url, headers=headers, status=404)
    current = testapp.get('/user/current', headers=headers, status=200).json_body
    assert current['personalia'] is None

    result = testapp.put_json(url, {
        'firstname': 'Alex',
        'surname': 'Example',
        'dateOfBirth': '1998-03-27',
        'gender': 'male',
        'phone': '91234567',
        'guardianPhone': '',
    }, headers=headers, status=200).json_body

    personalia = db.query(UserPersonalia).filter_by(user_uuid=user.uuid).one()
    db.refresh(personalia)
    assert personalia.firstname == 'Alex'
    assert personalia.lastname == 'Example'
    assert personalia.birthdate == date(1998, 3, 27)
    assert personalia.gender == Gender.male
    assert personalia.phone == '91234567'
    assert personalia.guardian_phone is None
    assert result == {
        'user_uuid': str(user.uuid),
        'firstname': 'Alex',
        'lastname': 'Example',
        'birthdate': '1998-03-27',
        'gender': 'male',
        'phone': '91234567',
        'guardian_phone': None,
        'created': personalia.created.timestamp(),
        'modified': personalia.modified.timestamp(),
    }


def test_update_user_personalia(testapp, db, user_personalia):
    user = user_personalia.user
    token, _ = testapp.auth_get_tokens(user.email, 'sixcharacters')
    created = user_personalia.created
    phone = user_personalia.phone

    result = testapp.put_json(f'/user/{user.uuid}/personalia', {
        'firstname': 'Robin',
        'surname': 'Updated',
        'dateOfBirth': '2000-04-15',
        'gender': 'female',
        'phone': phone,
        'guardianPhone': '',
    }, headers={'Authorization': 'Bearer ' + token}, status=200).json_body

    personalia = db.query(UserPersonalia).filter_by(user_uuid=user.uuid).one()
    db.refresh(personalia)
    assert personalia.firstname == 'Robin'
    assert personalia.lastname == 'Updated'
    assert personalia.birthdate == date(2000, 4, 15)
    assert personalia.gender == Gender.female
    assert personalia.phone == phone
    assert personalia.guardian_phone is None
    assert personalia.created == created
    assert result['user_uuid'] == str(user.uuid)
    assert result['firstname'] == 'Robin'
    assert result['modified'] == personalia.modified.timestamp()

    for url in ['/user/current', f'/user/{user.uuid}']:
        current = testapp.get(url, headers={
            'Authorization': 'Bearer ' + token,
        }, status=200).json_body
        assert current['personalia']['firstname'] == 'Robin'
        assert current['personalia']['lastname'] == 'Updated'
        assert current['personalia']['birthdate'] == '2000-04-15'
        assert current['personalia']['gender'] == 'female'
        assert current['personalia']['phone'] == phone


def test_get_user_personalia(testapp, user_personalia):
    user = user_personalia.user
    token, _ = testapp.auth_get_tokens(user.email, 'sixcharacters')

    result = testapp.get(f'/user/{user.uuid}/personalia', headers={
        'Authorization': 'Bearer ' + token,
    }, status=200).json_body

    assert result == {
        'user_uuid': str(user.uuid),
        'firstname': user_personalia.firstname,
        'lastname': user_personalia.lastname,
        'birthdate': '1998-03-27',
        'gender': 'male',
        'phone': user_personalia.phone,
        'guardian_phone': user_personalia.guardian_phone,
        'created': user_personalia.created.timestamp(),
        'modified': user_personalia.modified.timestamp(),
    }
