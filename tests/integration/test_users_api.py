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
