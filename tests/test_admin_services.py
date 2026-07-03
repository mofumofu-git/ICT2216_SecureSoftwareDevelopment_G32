from __future__ import annotations

import sys
import unittest
from contextlib import contextmanager
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def clear_app_package() -> None:
    for module_name in list(sys.modules):
        if module_name == "app" or module_name.startswith("app."):
            del sys.modules[module_name]


@contextmanager
def project_imports(project_dir: str):
    project_path = ROOT / project_dir
    clear_app_package()
    sys.path.insert(0, str(project_path))
    try:
        yield
    finally:
        sys.path.remove(str(project_path))
        clear_app_package()


class FakeUserRepository:
    def __init__(self):
        from app.models import User

        self.users = {
            1: User(
                user_id=1,
                user_name="Existing User",
                user_email="existing@example.com",
                account_status="active",
                enrolled_program="Information Security",
                cohort="2024",
            )
        }
        self.duplicate_email = False
        self.inserted_user = None
        self.updated_user = None
        self.updated_status_user = None

    def email_exists(self, email, exclude_user_id=None):
        return self.duplicate_email

    def insert_user(self, user):
        self.inserted_user = user
        return 42

    def find_by_id(self, user_id):
        return self.users.get(user_id)

    def update_user_details(self, user):
        self.updated_user = user

    def update_moderator_status(self, user):
        self.updated_status_user = user

    def update_account_status(self, user):
        self.updated_status_user = user


class FakeModuleRepository:
    def __init__(self):
        from app.models import Module

        self.module = Module(
            module_id=1,
            module_code="ICT2216",
            module_name="Secure Software Development",
        )
        self.updated_module = None
        self.moderator_assignments = None
        self.access_assignments = None

    def find_by_id(self, module_id):
        return self.module if module_id == self.module.module_id else None

    def module_code_exists(self, code, exclude_module_id=None):
        return False

    def update_module(self, module):
        self.updated_module = module

    def replace_moderators(self, module_id, assignments):
        self.moderator_assignments = assignments

    def replace_access_users(self, module_id, assignments):
        self.access_assignments = assignments


class FakeUserService:
    def __init__(self):
        from app.models import User

        self.active_user = User(user_id=1, user_name="Active User", account_status="active")
        self.disabled_user = User(user_id=2, user_name="Disabled User", account_status="disabled")
        self.active_moderator = User(
            user_id=3,
            user_name="Active Moderator",
            is_moderator=True,
            account_status="active",
        )
        self.disabled_moderator = User(
            user_id=4,
            user_name="Disabled Moderator",
            is_moderator=True,
            account_status="disabled",
        )

    def get_users(self):
        return [self.active_user, self.disabled_user, self.active_moderator]

    def get_moderator_users(self):
        return [self.active_moderator, self.disabled_moderator]


class AdminServiceTests(unittest.TestCase):
    def test_create_user_requires_programme_and_cohort(self):
        with project_imports("flask_admin_backend"):
            from app.services.users import UserService

            service = UserService(FakeUserRepository())

            with self.assertRaisesRegex(ValueError, "All fields are required"):
                service.create_user(
                    name="Ben",
                    email="ben@example.com",
                    password="password123",
                    is_moderator=False,
                    enrolled_program="",
                    cohort="2024",
                )

    def test_create_user_builds_user_model_and_hashes_password(self):
        with project_imports("flask_admin_backend"):
            from app.services.users import UserService

            repository = FakeUserRepository()
            service = UserService(repository)

            user_id = service.create_user(
                name="Ben",
                email="ben@example.com",
                password="Password123!",
                is_moderator=True,
                enrolled_program="Cyber Security",
                cohort="2026",
            )

            self.assertEqual(user_id, 42)
            self.assertEqual(repository.inserted_user.user_name, "Ben")
            self.assertEqual(repository.inserted_user.user_email, "ben@example.com")
            self.assertTrue(repository.inserted_user.is_moderator)
            self.assertEqual(repository.inserted_user.enrolled_program, "Cyber Security")
            self.assertEqual(repository.inserted_user.cohort, "2026")
            self.assertNotEqual(repository.inserted_user.user_password_hash, "Password123!")

    def test_update_user_details_updates_existing_user_model(self):
        with project_imports("flask_admin_backend"):
            from app.services.users import UserService

            repository = FakeUserRepository()
            service = UserService(repository)

            result = service.update_user_details(
                user_id=1,
                name="Updated User",
                email="updated@example.com",
                enrolled_program="Software Engineering",
                cohort="2025",
            )

            self.assertEqual(repository.updated_user.user_id, 1)
            self.assertEqual(repository.updated_user.user_name, "Updated User")
            self.assertEqual(repository.updated_user.user_email, "updated@example.com")
            self.assertEqual(repository.updated_user.enrolled_program, "Software Engineering")
            self.assertEqual(repository.updated_user.cohort, "2025")
            self.assertEqual(
                result["changed_fields"],
                ["user_name", "user_email", "enrolled_program", "cohort"],
            )

    def test_module_access_assignments_only_allow_active_users(self):
        with project_imports("flask_admin_backend"):
            from app.services.modules import ModuleService

            repository = FakeModuleRepository()
            service = ModuleService(repository, FakeUserService())

            service.update_module_access_users(1, [1, 3])

            self.assertEqual([assignment.user_id for assignment in repository.access_assignments], [1, 3])
            with self.assertRaisesRegex(ValueError, "Only active users"):
                service.update_module_access_users(1, [2])

    def test_module_moderator_assignments_only_allow_active_moderators(self):
        with project_imports("flask_admin_backend"):
            from app.services.modules import ModuleService

            repository = FakeModuleRepository()
            service = ModuleService(repository, FakeUserService())

            service.update_module_moderators(1, [3])

            self.assertEqual([assignment.user_id for assignment in repository.moderator_assignments], [3])
            with self.assertRaisesRegex(ValueError, "Only active moderator"):
                service.update_module_moderators(1, [4])


if __name__ == "__main__":
    unittest.main()
