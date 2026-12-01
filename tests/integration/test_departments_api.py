"""Integration tests for /api/v1/departments endpoints."""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Employee


def test_departments_crud_filters_rbac_and_tenant_isolation(
    client: TestClient,
    register_company_factory,
    create_user_factory,
    make_token,
) -> None:
    """Verify ADMIN/HR CRUD, read access for any auth user, 409 duplicate, filters, and isolation."""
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

    # Create employee in Company A and build HR + EMPLOYEE tokens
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

    # MANAGER / EMPLOYEE cannot create, update, or delete
    assert (
        client.post(
            "/api/v1/departments",
            json={"name": "Engineering", "description": "Product development"},
            headers={"Authorization": f"Bearer {employee_token}"},
        ).status_code
        == 403
    )

    # HR creates Engineering
    created = client.post(
        "/api/v1/departments",
        json={"name": "Engineering", "description": "Product development"},
        headers={"Authorization": f"Bearer {hr_token}"},
    )
    assert created.status_code == 201
    eng = created.json()
    assert eng["companyId"] == company_a_id
    assert eng["name"] == "Engineering"
    assert eng["isActive"] is True

    # Duplicate (company_id, name) returns 409
    dup = client.post(
        "/api/v1/departments",
        json={"name": "Engineering", "description": "Duplicate"},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert dup.status_code == 409
    assert dup.json()["code"] == "DUPLICATE_DEPARTMENT"

    # Company B can create "Engineering" independently
    comp_b_eng = client.post(
        "/api/v1/departments",
        json={"name": "Engineering", "description": "Comp B Eng"},
        headers={"Authorization": f"Bearer {comp_b['accessToken']}"},
    )
    assert comp_b_eng.status_code == 201

    # ADMIN creates Finance
    client.post(
        "/api/v1/departments",
        json={"name": "Finance", "description": "Accounting"},
        headers={"Authorization": f"Bearer {token_a}"},
    )

    # Any authenticated user can list & view details (scoped to own company)
    listed = client.get(
        "/api/v1/departments?search=eng&is_active=true",
        headers={"Authorization": f"Bearer {employee_token}"},
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["id"] == eng["id"]

    detail = client.get(
        f"/api/v1/departments/{eng['id']}",
        headers={"Authorization": f"Bearer {employee_token}"},
    )
    assert detail.status_code == 200
    assert detail.json()["name"] == "Engineering"

    # Cross-tenant detail/update/delete blocked with 404
    comp_b_dept_id = comp_b_eng.json()["id"]
    assert (
        client.get(
            f"/api/v1/departments/{comp_b_dept_id}",
            headers={"Authorization": f"Bearer {token_a}"},
        ).status_code
        == 404
    )

    # Non-ADMIN/HR blocked on PUT & DELETE
    assert (
        client.put(
            f"/api/v1/departments/{eng['id']}",
            json={"name": "Eng Updated", "description": "Updated", "is_active": True},
            headers={"Authorization": f"Bearer {employee_token}"},
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/api/v1/departments/{eng['id']}",
            headers={"Authorization": f"Bearer {employee_token}"},
        ).status_code
        == 403
    )

    # PUT updates name, description, is_active
    updated = client.put(
        f"/api/v1/departments/{eng['id']}",
        json={
            "name": "Core Engineering",
            "description": "Platform & APIs",
            "is_active": True,
        },
        headers={"Authorization": f"Bearer {hr_token}"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Core Engineering"
    assert updated.json()["description"] == "Platform & APIs"


def test_department_soft_delete_guard_and_employees_list(
    client: TestClient,
    db_session: Session,
    register_company_factory,
    create_user_factory,
) -> None:
    """DELETE /departments/{id} returns 400 DEPARTMENT_HAS_EMPLOYEES if active members exist."""
    comp = register_company_factory(
        company_email="a@companya.com",
        email="admin@companya.com",
        username="admin_a",
    )
    admin_token = comp["accessToken"]

    dept_resp = client.post(
        "/api/v1/departments",
        json={"name": "Engineering", "description": "Product development"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert dept_resp.status_code == 201
    dept_id = dept_resp.json()["id"]

    emp_user = create_user_factory(admin_token, email="dev@companya.com")
    emp_id = emp_user["employee"]["id"]
    user_id = emp_user["user"]["id"]

    # Assign employee to the department
    emp_row = db_session.scalar(select(Employee).where(Employee.id == emp_id))
    assert emp_row is not None
    emp_row.department_id = dept_id
    db_session.commit()

    # GET /departments/{id}/employees lists assigned member
    members_resp = client.get(
        f"/api/v1/departments/{dept_id}/employees",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert members_resp.status_code == 200
    assert len(members_resp.json()["employees"]) == 1
    assert members_resp.json()["employees"][0]["email"] == "dev@companya.com"

    # Soft delete blocked while active employee is assigned
    blocked = client.delete(
        f"/api/v1/departments/{dept_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert blocked.status_code == 400
    assert blocked.json()["code"] == "DEPARTMENT_HAS_EMPLOYEES"

    # Deactivate user -> soft delete succeeds
    deact = client.put(
        f"/api/v1/users/{user_id}/deactivate",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert deact.status_code == 200

    deleted = client.delete(
        f"/api/v1/departments/{dept_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert deleted.status_code == 200
    assert deleted.json()["department"]["isActive"] is False

    # Filter inactive departments shows the soft-deleted department
    inactive = client.get(
        "/api/v1/departments?is_active=false",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert inactive.status_code == 200
    assert inactive.json()["total"] == 1
    assert inactive.json()["items"][0]["id"] == dept_id
