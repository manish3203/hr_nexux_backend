"""Integration tests for /api/v1/designations endpoints."""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Employee


def test_designations_crud_filters_rbac_and_tenant_isolation(
    client: TestClient,
    register_company_factory,
    create_user_factory,
    make_token,
) -> None:
    """Verify ADMIN/HR CRUD, read access for any auth user, unique title 409, filters, and isolation."""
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

    emp = create_user_factory(token_a, email="hr@companya.com")
    hr_token = make_token(
        user_id=emp["user"]["id"],
        employee_id=emp["employee"]["id"],
        company_id=company_a_id,
        roles=["EMPLOYEE", "HR"],
    )
    employee_token = make_token(
        user_id=emp["user"]["id"],
        employee_id=emp["employee"]["id"],
        company_id=company_a_id,
        roles=["EMPLOYEE"],
    )

    # EMPLOYEE cannot create
    assert (
        client.post(
            "/api/v1/designations",
            json={"title": "Software Engineer", "level": "L3"},
            headers={"Authorization": f"Bearer {employee_token}"},
        ).status_code
        == 403
    )

    # HR creates designation
    created = client.post(
        "/api/v1/designations",
        json={
            "title": "Software Engineer",
            "description": "Backend engineering",
            "level": "L3",
        },
        headers={"Authorization": f"Bearer {hr_token}"},
    )
    assert created.status_code == 201
    swe = created.json()
    assert swe["companyId"] == company_a_id
    assert swe["title"] == "Software Engineer"
    assert swe["level"] == "L3"
    assert swe["isActive"] is True

    # Duplicate title (case-insensitive) in same company -> 409
    dup = client.post(
        "/api/v1/designations",
        json={"title": "software engineer", "level": "L4"},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert dup.status_code == 409
    assert dup.json()["code"] == "DUPLICATE_DESIGNATION"

    # Company B can create same title independently
    comp_b_swe = client.post(
        "/api/v1/designations",
        json={"title": "Software Engineer", "level": "L3"},
        headers={"Authorization": f"Bearer {comp_b['accessToken']}"},
    )
    assert comp_b_swe.status_code == 201

    # Create second designation in Company A at L4
    client.post(
        "/api/v1/designations",
        json={"title": "Staff Engineer", "description": "Architecture", "level": "L4"},
        headers={"Authorization": f"Bearer {token_a}"},
    )

    # Filter by search, level, is_active as any authenticated user
    filtered = client.get(
        "/api/v1/designations?search=eng&level=L4&is_active=true",
        headers={"Authorization": f"Bearer {employee_token}"},
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["title"] == "Staff Engineer"

    # Detail
    detail = client.get(
        f"/api/v1/designations/{swe['id']}",
        headers={"Authorization": f"Bearer {employee_token}"},
    )
    assert detail.status_code == 200
    assert detail.json()["title"] == "Software Engineer"

    # Cross-tenant isolation
    assert (
        client.get(
            f"/api/v1/designations/{comp_b_swe.json()['id']}",
            headers={"Authorization": f"Bearer {token_a}"},
        ).status_code
        == 404
    )

    # Non-ADMIN/HR blocked on PUT & DELETE
    assert (
        client.put(
            f"/api/v1/designations/{swe['id']}",
            json={"title": "Updated", "level": "L4", "is_active": True},
            headers={"Authorization": f"Bearer {employee_token}"},
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/api/v1/designations/{swe['id']}",
            headers={"Authorization": f"Bearer {employee_token}"},
        ).status_code
        == 403
    )

    # PUT update
    updated = client.put(
        f"/api/v1/designations/{swe['id']}",
        json={
            "title": "Senior Software Engineer",
            "description": "Senior backend role",
            "level": "L4",
            "is_active": True,
        },
        headers={"Authorization": f"Bearer {hr_token}"},
    )
    # Conflicts with existing "Staff Engineer" only if renamed to "Staff Engineer";
    # "Senior Software Engineer" succeeds:
    assert updated.status_code == 200
    assert updated.json()["title"] == "Senior Software Engineer"
    assert updated.json()["level"] == "L4"

    # Renaming to an existing title fails with 409
    conflict = client.put(
        f"/api/v1/designations/{swe['id']}",
        json={"title": "Staff Engineer", "level": "L4", "is_active": True},
        headers={"Authorization": f"Bearer {hr_token}"},
    )
    assert conflict.status_code == 409
    assert conflict.json()["code"] == "DUPLICATE_DESIGNATION"


def test_designation_soft_delete_in_use_guard(
    client: TestClient,
    db_session: Session,
    register_company_factory,
    create_user_factory,
) -> None:
    """DELETE /designations/{id} returns 400 DESIGNATION_IN_USE while active employees hold it."""
    comp = register_company_factory(
        company_email="a@companya.com",
        email="admin@companya.com",
        username="admin_a",
    )
    admin_token = comp["accessToken"]

    desig_resp = client.post(
        "/api/v1/designations",
        json={"title": "QA Engineer", "description": "Quality assurance", "level": "L2"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert desig_resp.status_code == 201
    desig_id = desig_resp.json()["id"]

    emp_user = create_user_factory(admin_token, email="qa@companya.com")
    emp_id = emp_user["employee"]["id"]
    user_id = emp_user["user"]["id"]

    emp_row = db_session.scalar(select(Employee).where(Employee.id == emp_id))
    assert emp_row is not None
    emp_row.designation_id = desig_id
    db_session.commit()

    blocked = client.delete(
        f"/api/v1/designations/{desig_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert blocked.status_code == 400
    assert blocked.json()["code"] == "DESIGNATION_IN_USE"

    # Deactivate user -> soft delete succeeds
    assert (
        client.put(
            f"/api/v1/users/{user_id}/deactivate",
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 200
    )

    deleted = client.delete(
        f"/api/v1/designations/{desig_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert deleted.status_code == 200
    assert deleted.json()["designation"]["isActive"] is False

    inactive = client.get(
        "/api/v1/designations?is_active=false",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert inactive.status_code == 200
    assert inactive.json()["total"] == 1
    assert inactive.json()["items"][0]["id"] == desig_id
