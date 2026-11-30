"""Integration tests for /api/v1/users*, roles RBAC, /me, and multi-tenant isolation."""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import verify_password
from app.models import Role, User


def _assert_no_sensitive_fields(payload: object) -> None:
    serialized = str(payload)
    assert "password_hash" not in serialized
    assert "passwordHash" not in serialized
    assert "failed_login_attempts" not in serialized
    assert "failedLoginAttempts" not in serialized


def test_create_user_permissions_temp_password_and_company_isolation(
    client: TestClient,
    db_session: Session,
    register_company_factory,
    create_user_factory,
    make_token,
) -> None:
    """ADMIN/HR can create users; MANAGER/EMPLOYEE get 403; companyId in body is ignored."""
    reg = register_company_factory(
        company_email="hr@companya.com",
        email="admin@companya.com",
        username="admin_a",
    )
    admin_token = reg["accessToken"]
    company_id = reg["company"]["id"]

    # Create a user via ADMIN while trying to spoof companyId in request body
    spoof_resp = client.post(
        "/api/v1/users",
        json={
            "firstName": "Bob",
            "lastName": "HR",
            "email": "bob@companya.com",
            "phone": "123456",
            "employeeCode": "EMP100",
            "joiningDate": "2026-11-10",
            "companyId": 999999,
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert spoof_resp.status_code == 201
    bob_data = spoof_resp.json()
    _assert_no_sensitive_fields(bob_data)
    assert bob_data["user"]["companyId"] == company_id
    assert bob_data["employee"]["companyId"] == company_id
    assert len(bob_data["temporaryPassword"]) == 12
    assert bob_data["user"]["roles"] == ["EMPLOYEE"]

    stored_bob = db_session.scalar(select(User).where(User.email == "bob@companya.com"))
    assert stored_bob is not None
    assert stored_bob.password_hash != bob_data["temporaryPassword"]
    assert verify_password(bob_data["temporaryPassword"], stored_bob.password_hash) is True

    # Assign HR role to Bob and confirm HR can also create users
    assign_hr = client.post(
        f"/api/v1/users/{bob_data['user']['id']}/roles",
        json={"role": "HR"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert assign_hr.status_code == 200

    hr_token = make_token(
        user_id=bob_data["user"]["id"],
        employee_id=bob_data["employee"]["id"],
        company_id=company_id,
        roles=["EMPLOYEE", "HR"],
    )
    created_by_hr = create_user_factory(hr_token, email="carol@companya.com")
    assert created_by_hr["user"]["companyId"] == company_id

    # MANAGER and EMPLOYEE receive 403
    for forbidden_roles in (["EMPLOYEE"], ["EMPLOYEE", "MANAGER"]):
        token = make_token(
            user_id=created_by_hr["user"]["id"],
            employee_id=created_by_hr["employee"]["id"],
            company_id=company_id,
            roles=forbidden_roles,
        )
        denied = client.post(
            "/api/v1/users",
            json={
                "firstName": "No",
                "lastName": "Perm",
                "email": "noperm@companya.com",
                "joiningDate": "2026-11-15",
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        assert denied.status_code == 403
        assert denied.json()["code"] == "FORBIDDEN"


def test_roles_management_and_multi_tenant_isolation(
    client: TestClient,
    db_session: Session,
    register_company_factory,
    create_user_factory,
) -> None:
    """Verify role assignment/removal rules, last-ADMIN protection, and cross-tenant isolation."""
    comp_a = register_company_factory(
        company_email="a@companya.com",
        email="admin@companya.com",
        username="admin_a",
    )
    comp_b = register_company_factory(
        company_email="b@companyb.com",
        email="admin@companyb.com",
        username="admin_b",
    )
    token_a = comp_a["accessToken"]
    token_b = comp_b["accessToken"]
    admin_a_id = comp_a["user"]["id"]
    admin_b_id = comp_b["user"]["id"]

    roles_by_name = {
        r.name: r.id for r in db_session.scalars(select(Role)).all() if r.name
    }

    # Cannot remove EMPLOYEE or last ADMIN
    rm_emp = client.delete(
        f"/api/v1/users/{admin_a_id}/roles/{roles_by_name['EMPLOYEE']}",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert rm_emp.status_code == 400
    assert rm_emp.json()["code"] == "FORBIDDEN_ROLE_CHANGE"

    rm_last_admin = client.delete(
        f"/api/v1/users/{admin_a_id}/roles/{roles_by_name['ADMIN']}",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert rm_last_admin.status_code == 400
    assert rm_last_admin.json()["code"] == "FORBIDDEN_ROLE_CHANGE"

    # Assign MANAGER to a new user in Company A and remove it cleanly
    user_a2 = create_user_factory(token_a, email="user2@companya.com")
    user_a2_id = user_a2["user"]["id"]

    add_mgr = client.post(
        f"/api/v1/users/{user_a2_id}/roles",
        json={"role": "MANAGER"},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert add_mgr.status_code == 200
    assert {r["name"] for r in add_mgr.json()["roles"]} == {"EMPLOYEE", "MANAGER"}

    rm_mgr = client.delete(
        f"/api/v1/users/{user_a2_id}/roles/{roles_by_name['MANAGER']}",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert rm_mgr.status_code == 200
    assert [r["name"] for r in rm_mgr.json()["roles"]] == ["EMPLOYEE"]

    # Company A cannot touch Company B's user
    cross_assign = client.post(
        f"/api/v1/users/{admin_b_id}/roles",
        json={"role": "HR"},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert cross_assign.status_code == 404
    assert cross_assign.json()["code"] == "NOT_FOUND"

    cross_delete = client.delete(
        f"/api/v1/users/{admin_b_id}/roles/{roles_by_name['ADMIN']}",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert cross_delete.status_code == 404
    assert cross_delete.json()["code"] == "NOT_FOUND"

    # GET /me returns isolated profile for Company B admin
    me_b = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token_b}"})
    assert me_b.status_code == 200
    _assert_no_sensitive_fields(me_b.json())
    assert me_b.json()["companyId"] == comp_b["company"]["id"]
    assert me_b.json()["user"]["email"] == "admin@companyb.com"


def test_list_users_and_roles_endpoints(
    client: TestClient,
    register_company_factory,
    create_user_factory,
    make_token,
) -> None:
    """GET /users and GET /roles enforce ADMIN/HR RBAC, pagination, and tenant isolation."""
    comp_a = register_company_factory(
        company_email="a@companya.com",
        email="admin@companya.com",
        username="admin_a",
    )
    comp_b = register_company_factory(
        company_email="b@companyb.com",
        email="admin@companyb.com",
        username="admin_b",
    )
    token_a = comp_a["accessToken"]
    company_a_id = comp_a["company"]["id"]

    emp_a = create_user_factory(token_a, email="emp1@companya.com")
    create_user_factory(comp_b["accessToken"], email="emp1@companyb.com")

    # Assign HR to emp_a and test HR access
    client.post(
        f"/api/v1/users/{emp_a['user']['id']}/roles",
        json={"role": "HR"},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    hr_token = make_token(
        user_id=emp_a["user"]["id"],
        employee_id=emp_a["employee"]["id"],
        company_id=company_a_id,
        roles=["EMPLOYEE", "HR"],
    )

    users_resp = client.get(
        "/api/v1/users?limit=10&offset=0",
        headers={"Authorization": f"Bearer {hr_token}"},
    )
    assert users_resp.status_code == 200
    _assert_no_sensitive_fields(users_resp.json())
    assert users_resp.json()["total"] == 2
    assert {item["user"]["email"] for item in users_resp.json()["items"]} == {
        "admin@companya.com",
        "emp1@companya.com",
    }

    roles_resp = client.get(
        "/api/v1/roles",
        headers={"Authorization": f"Bearer {hr_token}"},
    )
    assert roles_resp.status_code == 200
    assert [r["name"] for r in roles_resp.json()["roles"]] == [
        "ADMIN",
        "HR",
        "MANAGER",
        "EMPLOYEE",
    ]

    # MANAGER and EMPLOYEE receive 403 on GET /users and GET /roles
    for denied_roles in (["EMPLOYEE"], ["EMPLOYEE", "MANAGER"]):
        denied_token = make_token(
            user_id=emp_a["user"]["id"],
            employee_id=emp_a["employee"]["id"],
            company_id=company_a_id,
            roles=denied_roles,
        )
        assert (
            client.get(
                "/api/v1/users",
                headers={"Authorization": f"Bearer {denied_token}"},
            ).status_code
            == 403
        )
        assert (
            client.get(
                "/api/v1/roles",
                headers={"Authorization": f"Bearer {denied_token}"},
            ).status_code
            == 403
        )


def test_deactivate_activate_and_reset_password_endpoints(
    client: TestClient,
    db_session: Session,
    register_company_factory,
    create_user_factory,
    make_token,
) -> None:
    """Verify deactivate/activate lifecycle, login blocking, and admin/HR password reset."""
    comp_a = register_company_factory(
        company_email="a@companya.com",
        email="admin@companya.com",
        username="admin_a",
        password="Password123",
    )
    comp_b = register_company_factory(
        company_email="b@companyb.com",
        email="admin@companyb.com",
        username="admin_b",
        password="Password123",
    )
    token_a = comp_a["accessToken"]
    company_a_id = comp_a["company"]["id"]
    admin_a_id = comp_a["user"]["id"]

    user_a2 = create_user_factory(token_a, email="user2@companya.com")
    user_a2_id = user_a2["user"]["id"]
    user_a2_emp_id = user_a2["employee"]["id"]

    # Assign HR role to user_a2
    client.post(
        f"/api/v1/users/{user_a2_id}/roles",
        json={"role": "HR"},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    hr_token = make_token(
        user_id=user_a2_id,
        employee_id=user_a2_emp_id,
        company_id=company_a_id,
        roles=["EMPLOYEE", "HR"],
    )

    # HR cannot deactivate or activate users (ADMIN only)
    assert (
        client.put(
            f"/api/v1/users/{admin_a_id}/deactivate",
            headers={"Authorization": f"Bearer {hr_token}"},
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"/api/v1/users/{admin_a_id}/activate",
            headers={"Authorization": f"Bearer {hr_token}"},
        ).status_code
        == 403
    )

    # ADMIN cannot self-deactivate
    self_deact = client.put(
        f"/api/v1/users/{admin_a_id}/deactivate",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert self_deact.status_code == 400
    assert self_deact.json()["code"] == "FORBIDDEN_USER_ACTION"

    # ADMIN deactivates user_a2 -> login is blocked with 403 ACCOUNT_INACTIVE
    deact = client.put(
        f"/api/v1/users/{user_a2_id}/deactivate",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert deact.status_code == 200
    assert deact.json()["user"]["isActive"] is False

    login_inactive = client.post(
        "/api/v1/auth/login",
        json={"email": "user2@companya.com", "password": user_a2["temporaryPassword"]},
    )
    assert login_inactive.status_code == 403
    assert login_inactive.json()["code"] == "ACCOUNT_INACTIVE"

    # Filter inactive users
    inactive_list = client.get(
        "/api/v1/users?isActive=false",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert inactive_list.status_code == 200
    assert inactive_list.json()["total"] == 1
    assert inactive_list.json()["items"][0]["user"]["id"] == user_a2_id

    # ADMIN reactivates user_a2
    act = client.put(
        f"/api/v1/users/{user_a2_id}/activate",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert act.status_code == 200
    assert act.json()["user"]["isActive"] is True

    # HR cannot reset ADMIN's password
    hr_reset_admin = client.post(
        f"/api/v1/users/{admin_a_id}/reset-password",
        headers={"Authorization": f"Bearer {hr_token}"},
    )
    assert hr_reset_admin.status_code == 403
    assert hr_reset_admin.json()["code"] == "FORBIDDEN"

    # ADMIN resets user_a2's password -> returns new temp password & sets mustChangePassword
    reset_resp = client.post(
        f"/api/v1/users/{user_a2_id}/reset-password",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert reset_resp.status_code == 200
    _assert_no_sensitive_fields(reset_resp.json())
    new_temp = reset_resp.json()["temporaryPassword"]
    assert len(new_temp) == 12
    assert reset_resp.json()["user"]["mustChangePassword"] is True

    stored = db_session.scalar(select(User).where(User.id == user_a2_id))
    assert stored is not None
    assert verify_password(new_temp, stored.password_hash) is True

    login_after_reset = client.post(
        "/api/v1/auth/login",
        json={"email": "user2@companya.com", "password": new_temp},
    )
    assert login_after_reset.status_code == 200
    assert login_after_reset.json()["mustChangePassword"] is True
    assert login_after_reset.json()["tokenScope"] == "password_change"

    # Cross-tenant isolation on deactivate, activate, reset-password
    comp_b_user_id = comp_b["user"]["id"]
    assert (
        client.put(
            f"/api/v1/users/{comp_b_user_id}/deactivate",
            headers={"Authorization": f"Bearer {token_a}"},
        ).status_code
        == 404
    )
    assert (
        client.put(
            f"/api/v1/users/{comp_b_user_id}/activate",
            headers={"Authorization": f"Bearer {token_a}"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/users/{comp_b_user_id}/reset-password",
            headers={"Authorization": f"Bearer {token_a}"},
        ).status_code
        == 404
    )
