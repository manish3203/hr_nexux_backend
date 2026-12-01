"""In-memory fake repositories and Unit-of-Work for isolated service unit tests."""

from copy import deepcopy
from datetime import date
from types import TracebackType

from app.models.auth import Role, User, UserRole
from app.models.company import Company
from app.models.employee import Employee
from app.models.organization import Department, Designation


class FakeCompanyRepository:
    """In-memory fake company repository."""

    def __init__(self, store: dict[int, Company]) -> None:
        self._store = store

    def get_by_id(self, company_id: int) -> Company | None:
        return self._store.get(company_id)

    def get_by_email(self, email: str) -> Company | None:
        return next((c for c in self._store.values() if c.email == email), None)

    def create(self, *, name: str, email: str) -> Company:
        next_id = max(self._store.keys(), default=0) + 1
        company = Company(id=next_id, name=name, email=email, is_active=True)
        self._store[next_id] = company
        return company

    def save(self, company: Company) -> Company:
        self._store[company.id] = company
        return company


class FakeDepartmentRepository:
    """In-memory fake department repository."""

    def __init__(self, store: dict[int, Department]) -> None:
        self._store = store

    def get_by_id_and_company(
        self, department_id: int, company_id: int
    ) -> Department | None:
        dept = self._store.get(department_id)
        if dept is not None and dept.company_id == company_id:
            return dept
        return None

    def get_by_company_and_name(
        self, company_id: int, name: str
    ) -> Department | None:
        target = name.lower()
        return next(
            (
                d
                for d in self._store.values()
                if d.company_id == company_id and d.name.lower() == target
            ),
            None,
        )

    def list_by_company(
        self,
        company_id: int,
        *,
        search: str | None = None,
        is_active: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Department], int]:
        matched: list[Department] = []
        term = search.strip().lower() if search else None
        for dept in sorted(self._store.values(), key=lambda d: d.id):
            if dept.company_id != company_id:
                continue
            if is_active is not None and bool(dept.is_active) is not is_active:
                continue
            if term:
                haystack = f"{dept.name} {dept.description or ''}".lower()
                if term not in haystack:
                    continue
            matched.append(dept)
        return matched[offset : offset + limit], len(matched)

    def create(
        self,
        *,
        company_id: int,
        name: str,
        description: str | None = None,
    ) -> Department:
        next_id = max(self._store.keys(), default=0) + 1
        dept = Department(
            id=next_id,
            company_id=company_id,
            name=name,
            description=description,
            is_active=True,
        )
        self._store[next_id] = dept
        return dept

    def save(self, department: Department) -> Department:
        self._store[department.id] = department
        return department


class FakeEmployeeRepository:
    """In-memory fake employee repository."""

    def __init__(
        self,
        store: dict[int, Employee],
        users_store: dict[int, User] | None = None,
    ) -> None:
        self._store = store
        self._users_store = users_store if users_store is not None else {}

    def get_by_id(self, employee_id: int) -> Employee | None:
        return self._store.get(employee_id)

    def get_by_id_and_company(self, employee_id: int, company_id: int) -> Employee | None:
        emp = self._store.get(employee_id)
        if emp is not None and emp.company_id == company_id:
            return emp
        return None

    def get_by_company_and_email(self, company_id: int, email: str) -> Employee | None:
        return next(
            (
                e
                for e in self._store.values()
                if e.company_id == company_id and e.email == email
            ),
            None,
        )

    def get_by_company_and_code(
        self, company_id: int, employee_code: str
    ) -> Employee | None:
        return next(
            (
                e
                for e in self._store.values()
                if e.company_id == company_id and e.employee_code == employee_code
            ),
            None,
        )

    def list_by_department_and_company(
        self, department_id: int, company_id: int
    ) -> list[Employee]:
        return [
            e
            for e in sorted(self._store.values(), key=lambda emp: emp.id)
            if e.company_id == company_id and e.department_id == department_id
        ]

    def _count_active_by_attr(
        self, attr_name: str, target_id: int, company_id: int
    ) -> int:
        inactive_statuses = {"INACTIVE", "TERMINATED", "RESIGNED"}
        count = 0
        for emp in self._store.values():
            if emp.company_id != company_id or getattr(emp, attr_name) != target_id:
                continue
            if (
                emp.employment_status is not None
                and emp.employment_status.upper() in inactive_statuses
            ):
                continue
            linked_user = next(
                (u for u in self._users_store.values() if u.employee_id == emp.id),
                None,
            )
            if linked_user is not None and not linked_user.is_active:
                continue
            count += 1
        return count

    def count_active_by_department(
        self, department_id: int, company_id: int
    ) -> int:
        return self._count_active_by_attr("department_id", department_id, company_id)

    def count_active_by_designation(
        self, designation_id: int, company_id: int
    ) -> int:
        return self._count_active_by_attr("designation_id", designation_id, company_id)

    def create(
        self,
        *,
        company_id: int,
        first_name: str,
        last_name: str,
        email: str,
        joining_date: date,
        phone: str | None = None,
        employee_code: str | None = None,
    ) -> Employee:
        next_id = max(self._store.keys(), default=0) + 1
        employee = Employee(
            id=next_id,
            company_id=company_id,
            employee_code=employee_code,
            first_name=first_name,
            last_name=last_name,
            email=email,
            phone=phone,
            joining_date=joining_date,
        )
        self._store[next_id] = employee
        return employee


class FakeUserRepository:
    """In-memory fake user repository."""

    def __init__(
        self,
        store: dict[int, User],
        employees_store: dict[int, Employee],
    ) -> None:
        self._store = store
        self._employees_store = employees_store

    def get_by_email(self, email: str) -> User | None:
        return next((u for u in self._store.values() if u.email == email), None)

    def get_by_username(self, username: str) -> User | None:
        return next((u for u in self._store.values() if u.username == username), None)

    def get_by_id_and_company(self, user_id: int, company_id: int) -> User | None:
        user = self._store.get(user_id)
        if user is None:
            return None
        emp = self._employees_store.get(user.employee_id)
        if emp is None or emp.company_id != company_id:
            return None
        return user

    def list_by_company(
        self,
        company_id: int,
        *,
        is_active: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[tuple[User, Employee]], int]:
        matched: list[tuple[User, Employee]] = []
        for user in sorted(self._store.values(), key=lambda u: u.id):
            emp = self._employees_store.get(user.employee_id)
            if emp is None or emp.company_id != company_id:
                continue
            if is_active is not None and bool(user.is_active) is not is_active:
                continue
            matched.append((user, emp))
        total = len(matched)
        return matched[offset : offset + limit], total

    def create(
        self,
        *,
        employee_id: int,
        username: str,
        email: str,
        password_hash: str,
        must_change_password: bool,
    ) -> User:
        next_id = max(self._store.keys(), default=0) + 1
        user = User(
            id=next_id,
            employee_id=employee_id,
            username=username,
            email=email,
            password_hash=password_hash,
            is_active=True,
            must_change_password=must_change_password,
            failed_login_attempts=0,
            locked_until=None,
        )
        self._store[next_id] = user
        return user

    def save(self, user: User) -> User:
        self._store[user.id] = user
        return user


class FakeRoleRepository:
    """In-memory fake role and user_roles repository."""

    def __init__(
        self,
        roles_store: dict[int, Role],
        user_roles_store: list[UserRole],
        users_store: dict[int, User],
        employees_store: dict[int, Employee],
    ) -> None:
        self._roles_store = roles_store
        self._user_roles_store = user_roles_store
        self._users_store = users_store
        self._employees_store = employees_store
        self.fail_on_assign = False

    def get_by_name(self, name: str) -> Role | None:
        return next((r for r in self._roles_store.values() if r.name == name), None)

    def get_by_id(self, role_id: int) -> Role | None:
        return self._roles_store.get(role_id)

    def list_all(self) -> list[Role]:
        return sorted(self._roles_store.values(), key=lambda r: r.id)

    def get_user_roles(self, user_id: int) -> list[Role]:
        role_ids = [ur.role_id for ur in self._user_roles_store if ur.user_id == user_id]
        roles = [self._roles_store[rid] for rid in role_ids if rid in self._roles_store]
        return sorted(roles, key=lambda r: r.id)

    def get_roles_for_users(self, user_ids: list[int]) -> dict[int, list[Role]]:
        return {uid: self.get_user_roles(uid) for uid in user_ids}

    def has_user_role(self, user_id: int, role_id: int) -> bool:
        return any(
            ur.user_id == user_id and ur.role_id == role_id
            for ur in self._user_roles_store
        )

    def assign_role(self, user_id: int, role_id: int) -> UserRole:
        if self.fail_on_assign:
            raise RuntimeError("Simulated database failure during role assignment")
        next_id = max((ur.id for ur in self._user_roles_store), default=0) + 1
        ur = UserRole(id=next_id, user_id=user_id, role_id=role_id)
        self._user_roles_store.append(ur)
        return ur

    def remove_role(self, user_id: int, role_id: int) -> None:
        self._user_roles_store[:] = [
            ur
            for ur in self._user_roles_store
            if not (ur.user_id == user_id and ur.role_id == role_id)
        ]

    def count_company_users_with_role(self, company_id: int, role_name: str) -> int:
        role = self.get_by_name(role_name)
        if role is None:
            return 0
        user_ids: set[int] = set()
        for ur in self._user_roles_store:
            if ur.role_id != role.id:
                continue
            user = self._users_store.get(ur.user_id)
            if user is None:
                continue
            emp = self._employees_store.get(user.employee_id)
            if emp is not None and emp.company_id == company_id:
                user_ids.add(user.id)
        return len(user_ids)

    def count_active_company_users_with_role(
        self, company_id: int, role_name: str
    ) -> int:
        role = self.get_by_name(role_name)
        if role is None:
            return 0
        user_ids: set[int] = set()
        for ur in self._user_roles_store:
            if ur.role_id != role.id:
                continue
            user = self._users_store.get(ur.user_id)
            if user is None or not user.is_active:
                continue
            emp = self._employees_store.get(user.employee_id)
            if emp is not None and emp.company_id == company_id:
                user_ids.add(user.id)
        return len(user_ids)


class FakeDesignationRepository:
    """In-memory fake designation repository."""

    def __init__(self, store: dict[int, Designation]) -> None:
        self._store = store

    def get_by_id_and_company(
        self, designation_id: int, company_id: int
    ) -> Designation | None:
        desig = self._store.get(designation_id)
        if desig is not None and desig.company_id == company_id:
            return desig
        return None

    def get_by_company_and_title(
        self, company_id: int, title: str
    ) -> Designation | None:
        target = title.lower()
        return next(
            (
                d
                for d in self._store.values()
                if d.company_id == company_id and d.title.lower() == target
            ),
            None,
        )

    def list_by_company(
        self,
        company_id: int,
        *,
        search: str | None = None,
        level: str | None = None,
        is_active: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Designation], int]:
        matched: list[Designation] = []
        term = search.strip().lower() if search else None
        lvl = level.strip().lower() if level else None
        for desig in sorted(self._store.values(), key=lambda d: d.id):
            if desig.company_id != company_id:
                continue
            if is_active is not None and bool(desig.is_active) is not is_active:
                continue
            if lvl and (desig.level or "").lower() != lvl:
                continue
            if term:
                haystack = f"{desig.title} {desig.description or ''}".lower()
                if term not in haystack:
                    continue
            matched.append(desig)
        return matched[offset : offset + limit], len(matched)

    def create(
        self,
        *,
        company_id: int,
        title: str,
        description: str | None = None,
        level: str | None = None,
    ) -> Designation:
        next_id = max(self._store.keys(), default=0) + 1
        desig = Designation(
            id=next_id,
            company_id=company_id,
            title=title,
            description=description,
            level=level,
            is_active=True,
        )
        self._store[next_id] = desig
        return desig

    def save(self, designation: Designation) -> Designation:
        self._store[designation.id] = designation
        return designation


class FakeUnitOfWork:
    """In-memory Unit-of-Work supporting snapshot rollback on exceptions."""

    def __init__(self, *, seed_roles: bool = True) -> None:
        self.companies_store: dict[int, Company] = {}
        self.departments_store: dict[int, Department] = {}
        self.designations_store: dict[int, Designation] = {}
        self.employees_store: dict[int, Employee] = {}
        self.users_store: dict[int, User] = {}
        self.roles_store: dict[int, Role] = {}
        self.user_roles_store: list[UserRole] = []

        if seed_roles:
            for idx, name in enumerate(["ADMIN", "HR", "MANAGER", "EMPLOYEE"], start=1):
                self.roles_store[idx] = Role(id=idx, name=name, description=f"{name} role")

        self.companies = FakeCompanyRepository(self.companies_store)
        self.departments = FakeDepartmentRepository(self.departments_store)
        self.designations = FakeDesignationRepository(self.designations_store)
        self.employees = FakeEmployeeRepository(self.employees_store, self.users_store)
        self.users = FakeUserRepository(self.users_store, self.employees_store)
        self.roles = FakeRoleRepository(
            self.roles_store,
            self.user_roles_store,
            self.users_store,
            self.employees_store,
        )
        self._snapshot: tuple[object, ...] | None = None
        self.committed = False
        self.rolled_back = False

    def __enter__(self) -> "FakeUnitOfWork":
        self._snapshot = (
            deepcopy(self.companies_store),
            deepcopy(self.departments_store),
            deepcopy(self.designations_store),
            deepcopy(self.employees_store),
            deepcopy(self.users_store),
            deepcopy(self.roles_store),
            deepcopy(self.user_roles_store),
        )
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        if exc_type is not None:
            self.rollback()
        else:
            self.commit()

    def commit(self) -> None:
        self.committed = True
        self._snapshot = None

    def rollback(self) -> None:
        self.rolled_back = True
        if self._snapshot is not None:
            c, d, dg, e, u, r, ur = self._snapshot
            self.companies_store.clear()
            self.companies_store.update(c)  # type: ignore[arg-type]
            self.departments_store.clear()
            self.departments_store.update(d)  # type: ignore[arg-type]
            self.designations_store.clear()
            self.designations_store.update(dg)  # type: ignore[arg-type]
            self.employees_store.clear()
            self.employees_store.update(e)  # type: ignore[arg-type]
            self.users_store.clear()
            self.users_store.update(u)  # type: ignore[arg-type]
            self.roles_store.clear()
            self.roles_store.update(r)  # type: ignore[arg-type]
            self.user_roles_store[:] = ur  # type: ignore[assignment]
            self._snapshot = None
