import uuid

PASSWORD = "example-password-123"
API = "/api/v1"


def login(client, email):
    token = client.post(
        f"{API}/auth/login", json={"email": email, "password": PASSWORD}
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def new_admin(client):
    unique = uuid.uuid4().hex
    email = f"admin-{unique}@example.com"
    client.post(
        f"{API}/auth/register",
        json={
            "organization_name": f"test-{unique}",
            "email": email,
            "password": PASSWORD,
        },
    )
    return login(client, email)


def add_user(client, headers, **changes):
    data = {
        "email": f"user-{uuid.uuid4().hex}@example.com",
        "password": PASSWORD,
        "role": "employee",
    } | changes
    return client.post(f"{API}/users", json=data, headers=headers)


def add_department(client, headers, name="Finance"):
    return client.post(f"{API}/departments", json={"name": name}, headers=headers)


def test_admin_can_create_department_and_employee(client, db):
    admin = new_admin(client)
    department = add_department(client, admin)
    assert department.status_code == 201

    response = add_user(client, admin, department_id=department.json()["id"])

    assert response.status_code == 201
    assert response.json()["role"] == "employee"
    assert "password" not in response.text


def test_employee_cannot_manage_the_organization(client, db):
    admin = new_admin(client)
    email = add_user(client, admin).json()["email"]
    employee = login(client, email)

    assert add_department(client, employee).status_code == 403
    assert add_user(client, employee).status_code == 403
    assert client.get(f"{API}/departments", headers=employee).status_code == 200


def test_login_is_required(client, db):
    assert add_department(client, {}).status_code == 401


def test_admin_cannot_create_a_more_powerful_role(client, db):
    admin = new_admin(client)

    assert add_user(client, admin, role="super_admin").status_code == 422
    assert add_user(client, admin, role="organization_admin").status_code == 422


def test_other_organizations_departments_are_invisible(client, db):
    first = new_admin(client)
    second = new_admin(client)
    department_id = add_department(client, first).json()["id"]

    listing = client.get(f"{API}/departments", headers=second)
    response = add_user(client, second, department_id=department_id)

    assert listing.json() == []
    assert response.status_code == 404