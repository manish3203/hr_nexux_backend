"""Designation management business logic."""

from dataclasses import dataclass
from datetime import datetime

from app.core.errors import (
    DesignationInUseError,
    DomainError,
    DuplicateDesignationError,
    ResourceNotFoundError,
)
from app.core.logging import get_logger
from app.models.organization import Designation
from app.repositories.interfaces import UnitOfWorkProtocol

logger = get_logger("services.designations")


@dataclass(frozen=True, slots=True)
class DesignationDTO:
    """Safe designation output DTO."""

    id: int
    company_id: int
    title: str
    description: str | None
    level: str | None
    is_active: bool
    created_at: datetime | None


@dataclass(frozen=True, slots=True)
class DesignationListResult:
    """Paginated list of designations within a company."""

    items: list[DesignationDTO]
    total: int
    limit: int
    offset: int


def _to_designation_dto(designation: Designation) -> DesignationDTO:
    return DesignationDTO(
        id=designation.id,
        company_id=designation.company_id,
        title=designation.title,
        description=designation.description,
        level=designation.level,
        is_active=bool(designation.is_active),
        created_at=designation.created_at,
    )


def _normalize_title(title: str) -> str:
    normalized = title.strip()
    if not normalized:
        raise DomainError(
            "Designation title cannot be blank",
            code="VALIDATION_ERROR",
            status_code=422,
        )
    return normalized


class DesignationService:
    """Encapsulates tenant-scoped designation CRUD and soft-delete protection."""

    def __init__(self, uow: UnitOfWorkProtocol) -> None:
        self._uow = uow

    def create_designation(
        self,
        *,
        company_id: int,
        title: str,
        description: str | None = None,
        level: str | None = None,
    ) -> DesignationDTO:
        """Create a designation in the caller's company, enforcing unique (company_id, title)."""
        normalized_title = _normalize_title(title)

        if (
            self._uow.designations.get_by_company_and_title(
                company_id, normalized_title
            )
            is not None
        ):
            raise DuplicateDesignationError()

        with self._uow:
            designation = self._uow.designations.create(
                company_id=company_id,
                title=normalized_title,
                description=description.strip() if description else None,
                level=level.strip() if level else None,
            )

        logger.info(
            "Created designation_id=%s company_id=%s", designation.id, company_id
        )
        return _to_designation_dto(designation)

    def list_designations(
        self,
        *,
        company_id: int,
        search: str | None = None,
        level: str | None = None,
        is_active: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> DesignationListResult:
        """List designations for the caller's company with search, level, and status filters."""
        rows, total = self._uow.designations.list_by_company(
            company_id,
            search=search,
            level=level,
            is_active=is_active,
            limit=limit,
            offset=offset,
        )
        return DesignationListResult(
            items=[_to_designation_dto(d) for d in rows],
            total=total,
            limit=limit,
            offset=offset,
        )

    def get_designation(
        self, *, company_id: int, designation_id: int
    ) -> DesignationDTO:
        """Fetch a single designation scoped to the caller's company."""
        designation = self._uow.designations.get_by_id_and_company(
            designation_id, company_id
        )
        if designation is None:
            raise ResourceNotFoundError("Designation not found")
        return _to_designation_dto(designation)

    def update_designation(
        self,
        *,
        company_id: int,
        designation_id: int,
        title: str,
        description: str | None = None,
        level: str | None = None,
        is_active: bool | None = None,
    ) -> DesignationDTO:
        """Update designation title, description, level, and active status."""
        designation = self._uow.designations.get_by_id_and_company(
            designation_id, company_id
        )
        if designation is None:
            raise ResourceNotFoundError("Designation not found")

        normalized_title = _normalize_title(title)
        existing = self._uow.designations.get_by_company_and_title(
            company_id, normalized_title
        )
        if existing is not None and existing.id != designation.id:
            raise DuplicateDesignationError()

        with self._uow:
            designation.title = normalized_title
            designation.description = description.strip() if description else None
            designation.level = level.strip() if level else None
            if is_active is not None:
                designation.is_active = is_active
            self._uow.designations.save(designation)

        logger.info(
            "Updated designation_id=%s company_id=%s", designation.id, company_id
        )
        return _to_designation_dto(designation)

    def soft_delete_designation(
        self, *, company_id: int, designation_id: int
    ) -> DesignationDTO:
        """Soft-delete a designation unless active employees are assigned to it."""
        designation = self._uow.designations.get_by_id_and_company(
            designation_id, company_id
        )
        if designation is None:
            raise ResourceNotFoundError("Designation not found")

        active_count = self._uow.employees.count_active_by_designation(
            designation_id, company_id
        )
        if active_count > 0:
            raise DesignationInUseError()

        with self._uow:
            designation.is_active = False
            self._uow.designations.save(designation)

        logger.info(
            "Soft-deleted designation_id=%s company_id=%s", designation.id, company_id
        )
        return _to_designation_dto(designation)
