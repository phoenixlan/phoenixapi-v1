def map_personalia_name(personalia):
    if personalia is None:
        return None

    return {
        'firstname': personalia.firstname,
        'lastname': personalia.lastname,
    }
