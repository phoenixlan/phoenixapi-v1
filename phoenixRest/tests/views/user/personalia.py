from phoenixRest.models.core.membership_personalia import MembershipPersonalia
from phoenixRest.models.core.user_personalia import Gender, UserPersonalia

from datetime import date

import pytest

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


def test_get_missing_user_personalia(testapp, user_without_personalia):
    """Ensures the personalia endpoint returns not found when no record exists."""
    token, _ = testapp.auth_get_tokens(user_without_personalia.email, 'sixcharacters')

    testapp.get(f'/user/{user_without_personalia.uuid}/personalia',
                headers={'Authorization': 'Bearer ' + token}, status=404)


def test_current_user_without_personalia(testapp, user_without_personalia):
    """Ensures the current user response represents missing personalia as null."""
    token, _ = testapp.auth_get_tokens(user_without_personalia.email, 'sixcharacters')

    current = testapp.get('/user/current', headers={
        'Authorization': 'Bearer ' + token,
    }, status=200).json_body

    assert current['personalia'] is None


def test_create_user_personalia(testapp, db, user_without_personalia):
    """Ensures creating personalia persists and returns the submitted details."""
    user = user_without_personalia
    token, _ = testapp.auth_get_tokens(user.email, 'sixcharacters')
    headers = {'Authorization': 'Bearer ' + token}
    url = f'/user/{user.uuid}/personalia'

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
    """Ensures updating personalia replaces details while preserving the creation time."""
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


@pytest.mark.parametrize('url_template', ['/user/current', '/user/{uuid}'])
def test_user_includes_updated_personalia(testapp, user_personalia, url_template):
    """Ensures user endpoints reflect changes made through the personalia endpoint."""
    user = user_personalia.user
    token, _ = testapp.auth_get_tokens(user.email, 'sixcharacters')

    testapp.put_json(f'/user/{user.uuid}/personalia', {
        'firstname': 'Robin',
        'surname': 'Updated',
        'dateOfBirth': '2000-04-15',
        'gender': 'female',
        'phone': user_personalia.phone,
        'guardianPhone': '',
    }, headers={'Authorization': 'Bearer ' + token}, status=200)

    current = testapp.get(url_template.format(uuid=user.uuid), headers={
        'Authorization': 'Bearer ' + token,
    }, status=200).json_body

    assert current['personalia']['firstname'] == 'Robin'
    assert current['personalia']['lastname'] == 'Updated'
    assert current['personalia']['birthdate'] == '2000-04-15'
    assert current['personalia']['gender'] == 'female'
    assert current['personalia']['phone'] == user_personalia.phone


def test_get_user_personalia(testapp, user_personalia):
    """Ensures the personalia endpoint returns all stored details and timestamps."""
    user = user_personalia.user
    token, _ = testapp.auth_get_tokens(user.email, 'sixcharacters')

    result = testapp.get(f'/user/{user.uuid}/personalia', headers={
        'Authorization': 'Bearer ' + token,
    }, status=200).json_body

    assert result == {
        'user_uuid': str(user.uuid),
        'firstname': user_personalia.firstname,
        'lastname': user_personalia.lastname,
        'birthdate': user_personalia.birthdate.isoformat(),
        'gender': user_personalia.gender.name,
        'phone': user_personalia.phone,
        'guardian_phone': user_personalia.guardian_phone,
        'created': user_personalia.created.timestamp(),
        'modified': user_personalia.modified.timestamp(),
    }
