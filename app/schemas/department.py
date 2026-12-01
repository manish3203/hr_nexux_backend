"""Pydantic schemas for department endpoints."""

from datetime import datetime

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from app.schemas.user import EmployeeSummary


class CreateDepartmentRequest(BaseModel):
    """ADMIN/HR payload to create a department in their company."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, max_length=100)
    description: str | None = None


class UpdateDepartmentRequest(BaseModel):
    """ADMIN/HR payload to update a department's name, description, or active status."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, max_length=100)
    description: str | None = None
    is_active: bool | None = Field(
        default=None,
        validation_alias=AliasChoices("is_active", "isActive"),
    )


class DepartmentResponse(BaseModel):
    """Public department representation."""

    id: int
    companyId: int
    name: str
    description: str | None = None
    isActive: bool
    createdAt: datetime | None = None
    updatedAt: datetime | None = None


class DepartmentListResponse(BaseModel):
    """Paginated response returned by GET /departments."""

    items: list[DepartmentResponse]
    total: int
    limit: int
    offset: int


class DepartmentDeleteResponse(BaseModel):
    """Response returned after soft-deleting a department."""

    department: DepartmentResponse
    message: str


class DepartmentEmployeesResponse(BaseModel):
    """Response returned by GET /departments/{id}/employees."""

    departmentId: int
    companyId: int
    employees: list[EmployeeSummary]
