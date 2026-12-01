"""Integration tests for /api/v1/company endpoints."""

from fastapi.testclient import TestClient


def test_get_company_any_authenticated_and_tenant_isolated(
    client: TestClient,
    register_company_factory,
    create_user_factory,
    make_token,
) -> None:
    """Any authenticated user reads only their own company; restricted/unauth requests fail."""
    comp_a = register_company_factory(
        company_name="Acme Alpha",
        company_email="alpha@acme.com",
        email="admin@alpha.com",
        username="admin_alpha",
    )
    comp_b = register_company_factory(
        company_name="Acme Beta",
        company_email="beta@acme.com",
        email="admin@beta.com",
        username="admin_beta",
    )

    # Unauthenticated rejected
    assert client.get("/api/v1/company").status_code == 401

    # Provision an employee in Company A and check all roles can read own company
    emp_a = create_user_factory(comp_a["accessToken"], email="emp@alpha.com")
    for roles in (["ADMIN", "EMPLOYEE"], ["EMPLOYEE", "HR"], ["EMPLOYEE", "MANAGER"], ["EMPLOYEE"]):
        token = make_token(
            user_id=emp_a["user"]["id"],
            employee_id=emp_a["employee"]["id"],
            company_id=comp_a["company"]["id"],
            roles=roles,
        )
        resp = client.get(
            "/api/v1/company",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["id"] == comp_a["company"]["id"]
        assert resp.json()["name"] == "Acme Alpha"

    # Company B user sees only Company B
    resp_b = client.get(
        "/api/v1/company",
        headers={"Authorization": f"Bearer {comp_b['accessToken']}"},
    )
    assert resp_b.status_code == 200
    assert resp_b.json()["id"] == comp_b["company"]["id"]
    assert resp_b.json()["name"] == "Acme Beta"

    # Restricted must-change-password token blocked
    login_temp = client.post(
        "/api/v1/auth/login",
        json={"email": "emp@alpha.com", "password": emp_a["temporaryPassword"]},
    )
    restricted_token = login_temp.json()["accessToken"]
    blocked = client.get(
        "/api/v1/company",
        headers={"Authorization": f"Bearer {restricted_token}"},
    )
    assert blocked.status_code == 403
    assert blocked.json()["code"] == "PASSWORD_CHANGE_REQUIRED"


def test_update_company_admin_only_unique_email_and_no_delete(
    client: TestClient,
    register_company_factory,
    create_user_factory,
    make_token,
) -> None:
    """PUT /company allows ADMIN, enforces unique email (409), blocks non-ADMIN, and disallows DELETE."""
    comp_a = register_company_factory(
        company_name="Acme Alpha",
        company_email="alpha@acme.com",
        email="admin@alpha.com",
        username="admin_alpha",
    )
    comp_b = register_company_factory(
        company_name="Acme Beta",
        company_email="beta@acme.com",
        email="admin@beta.com",
        username="admin_beta",
    )
    admin_a_token = comp_a["accessToken"]
    company_a_id = comp_a["company"]["id"]

    # Non-ADMIN roles receive 403 FORBIDDEN
    emp_a = create_user_factory(admin_a_token, email="hr@alpha.com")
    for non_admin_roles in (["EMPLOYEE"], ["EMPLOYEE", "HR"], ["EMPLOYEE", "MANAGER"]):
        token = make_token(
            user_id=emp_a["user"]["id"],
            employee_id=emp_a["employee"]["id"],
            company_id=company_a_id,
            roles=non_admin_roles,
        )
        denied = client.put(
            "/api/v1/company",
            json={
                "name": "Hacked Name",
                "email": "alpha@acme.com",
                "phone": "123",
                "address": "Addr",
                "website": "https://example.com",
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        assert denied.status_code == 403
        assert denied.json()["code"] == "FORBIDDEN"

    # ADMIN updates own company (keeping same email works)
    updated = client.put(
        "/api/v1/company",
        json={
            "name": "Acme Alpha Global",
            "email": "alpha@acme.com",
            "phone": "+1-555-0199",
            "address": "100 Market Street",
            "website": "https://alpha.acme.com",
        },
        headers={"Authorization": f"Bearer {admin_a_token}"},
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["id"] == company_a_id
    assert body["name"] == "Acme Alpha Global"
    assert body["email"] == "alpha@acme.com"
    assert body["phone"] == "+1-555-0199"
    assert body["address"] == "100 Market Street"
    assert body["website"] == "https://alpha.acme.com"

    # Updating to Company B's email returns 409 DUPLICATE_EMAIL
    conflict = client.put(
        "/api/v1/company",
        json={
            "name": "Acme Alpha Global",
            "email": comp_b["company"]["email"],
            "phone": "+1-555-0199",
            "address": "100 Market Street",
            "website": "https://alpha.acme.com",
        },
        headers={"Authorization": f"Bearer {admin_a_token}"},
    )
    assert conflict.status_code == 409
    assert conflict.json()["code"] == "DUPLICATE_EMAIL"

    # Company cannot be deleted through the API
    delete_resp = client.delete(
        "/api/v1/company",
        headers={"Authorization": f"Bearer {admin_a_token}"},
    )
    assert delete_resp.status_code == 405
