_users = []
_next_id = 1

def find_user_by_email(email):
    normalized = email.strip().lower()
    for user in _users:
        if user["email"] == normalized:
            return user
    return None

def find_user_by_id(user_id):
    for user in _users:
        if user["user_id"] == user_id:
            return user
    return None

def create_user(full_name, email, password_hash, role):
    global _next_id
    user = {
        "user_id": _next_id,
        "full_name": full_name.strip(),
        "email": email.strip().lower(),
        "password_hash": password_hash,
        "role": role.strip().lower(),
    }
    _next_id += 1
    _users.append(user)
    return user
