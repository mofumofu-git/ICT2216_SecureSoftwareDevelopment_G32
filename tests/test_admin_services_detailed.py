from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from support import project_imports


def admin_record(admin_id=1, name="Admin", email="admin@example.com", password_hash=""):
    return SimpleNamespace(
        admin_id=admin_id,
        admin_name=name,
        admin_email=email,
        admin_password=password_hash,
    )


def user_record(user_id=1, name="User", status="active", moderator=False):
    return SimpleNamespace(
        user_id=user_id,
        user_name=name,
        user_email=f"user{user_id}@example.com",
        account_status=status,
        is_moderator=moderator,
        enrolled_program="Security",
        cohort="2026",
    )


def module_record(module_id=1, code="ICT1000", name="Module"):
    return SimpleNamespace(
        module_id=module_id,
        module_code=code,
        module_name=name,
        module_description="",
        assigned_ids=[],
        assigned_names=[],
        access_ids=[],
        access_names=[],
        module_programs=[],
    )


def test_admin_authentication_rejects_missing_and_unknown_email():
    with project_imports("flask_admin_backend"):
        from app.auth.services import AuthService

        repository = Mock()
        repository.find_by_email.return_value = None
        service = AuthService(repository)

        with pytest.raises(ValueError, match="Invalid email or password"):
            service.authenticate_admin("", "ignored")
        with pytest.raises(ValueError, match="Invalid email or password"):
            service.authenticate_admin("missing@example.com", "ignored")
        repository.find_by_email.assert_called_once_with("missing@example.com")


def test_admin_authentication_returns_sanitized_record():
    with project_imports("flask_admin_backend"):
        from app.auth.services import AuthService
        from app.security import hash_password

        expected = admin_record(password_hash=hash_password("password"))
        repository = Mock()
        repository.find_by_email.return_value = expected
        result = AuthService(repository).authenticate_admin("admin@example.com", "password")
        assert result == {
            "admin_id": 1,
            "admin_email": "admin@example.com",
            "admin_name": "Admin",
        }
        assert "admin_password" not in result


def test_admin_authentication_rejects_incorrect_password():
    with project_imports("flask_admin_backend"):
        from app.auth.services import AuthService
        from app.security import hash_password

        repository = Mock()
        repository.find_by_email.return_value = admin_record(password_hash=hash_password("correct-password"))
        with pytest.raises(ValueError, match="Invalid email or password"):
            AuthService(repository).authenticate_admin("admin@example.com", "wrong-password")


def test_user_service_read_methods_delegate_arguments_and_results():
    with project_imports("flask_admin_backend"):
        from app.services.users import UserService

        repository = Mock()
        repository.find_by_role.return_value = ["role"]
        repository.find_all.return_value = ["all"]
        repository.find_moderators.return_value = ["moderator"]
        repository.find_by_id.return_value = "user"
        repository.email_exists.return_value = True
        service = UserService(repository)

        assert service.get_users_by_role(True) == ["role"]
        assert service.get_users() == ["all"]
        assert service.get_moderator_users() == ["moderator"]
        assert service.get_user(8) == "user"
        assert service.user_email_exists("USER@example.com") is True
        repository.find_by_role.assert_called_once_with(True)
        repository.find_by_id.assert_called_once_with(8)


def test_create_user_normalizes_fields_hashes_password_and_sets_active_status():
    with project_imports("flask_admin_backend"):
        from app.security import verify_password
        from app.services.users import UserService

        repository = Mock()
        repository.email_exists.return_value = False
        repository.insert_user.return_value = 17

        result = UserService(repository).create_user(
            "  Alice   Tan ",
            " ALICE@Example.COM ",
            "Password123!",
            1,
            " Cyber   Security ",
            " 2026 ",
        )

        assert result == 17
        created = repository.insert_user.call_args.args[0]
        assert created.user_name == "Alice Tan"
        assert created.user_email == "alice@example.com"
        assert created.is_moderator == 1
        assert created.account_status == "active"
        assert created.enrolled_program == "Cyber Security"
        assert created.cohort == "2026"
        assert verify_password(created.user_password_hash, "Password123!") is True


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"name": ""}, "All fields are required"),
        ({"email": "invalid"}, "valid email"),
        ({"password": "short"}, "at least 8"),
        ({"name": "x" * 65}, "64 characters or fewer"),
        ({"cohort": "x" * 33}, "32 characters or fewer"),
    ],
)
def test_create_user_rejects_invalid_fields(changes, message):
    with project_imports("flask_admin_backend"):
        from app.services.users import UserService

        values = {
            "name": "Alice",
            "email": "alice@example.com",
            "password": "Password123!",
            "is_moderator": False,
            "enrolled_program": "Security",
            "cohort": "2026",
        }
        values.update(changes)
        repository = Mock()
        repository.email_exists.return_value = False
        with pytest.raises(ValueError, match=message):
            UserService(repository).create_user(**values)
        repository.insert_user.assert_not_called()


def test_create_user_rejects_normalized_duplicate_email():
    with project_imports("flask_admin_backend"):
        from app.services.users import UserService

        repository = Mock()
        repository.email_exists.return_value = True
        with pytest.raises(ValueError, match="already exists"):
            UserService(repository).create_user(
                "Alice", " ALICE@EXAMPLE.COM ", "Password123!", False, "Security", "2026"
            )
        repository.email_exists.assert_called_once_with("alice@example.com")


@pytest.mark.parametrize("user_id", (0, -4))
def test_user_mutations_reject_invalid_ids(user_id):
    with project_imports("flask_admin_backend"):
        from app.services.users import UserService

        service = UserService(Mock())
        with pytest.raises(ValueError, match="Invalid user"):
            service.update_user_moderator_status(user_id, True)
        with pytest.raises(ValueError, match="Invalid user"):
            service.update_user_account_status(user_id, "active")
        with pytest.raises(ValueError, match="Invalid user"):
            service.delete_user(user_id)


def test_user_role_and_account_status_updates_validate_and_persist():
    with project_imports("flask_admin_backend"):
        from app.services.users import UserService

        user = user_record()
        repository = Mock()
        repository.find_by_id.return_value = user
        service = UserService(repository)

        service.update_user_moderator_status(1, 0)
        assert user.is_moderator is False
        repository.update_moderator_status.assert_called_once_with(user)

        service.update_user_account_status(1, "disabled")
        assert user.account_status == "disabled"
        repository.update_account_status.assert_called_once_with(user)

        with pytest.raises(ValueError, match="Invalid account status"):
            service.update_user_account_status(1, "deleted")


def test_user_updates_reject_missing_records_and_duplicate_email():
    with project_imports("flask_admin_backend"):
        from app.services.users import UserService

        repository = Mock()
        repository.find_by_id.return_value = None
        service = UserService(repository)
        with pytest.raises(ValueError, match="User not found"):
            service.update_user_moderator_status(9, True)

        repository.find_by_id.return_value = user_record(9)
        repository.email_exists.return_value = True
        with pytest.raises(ValueError, match="Another user"):
            service.update_user_details(9, "Name", "duplicate@example.com", "Security", "2026")
        repository.email_exists.assert_called_with("duplicate@example.com", exclude_user_id=9)


def test_update_user_details_normalizes_and_mutates_existing_record():
    with project_imports("flask_admin_backend"):
        from app.services.users import UserService

        user = user_record(4)
        repository = Mock()
        repository.find_by_id.return_value = user
        repository.email_exists.return_value = False
        UserService(repository).update_user_details(
            4, " Updated   Name ", " UPDATED@EXAMPLE.COM ", " Software   Engineering ", " 2027 "
        )
        assert (user.user_name, user.user_email) == ("Updated Name", "updated@example.com")
        assert (user.enrolled_program, user.cohort) == ("Software Engineering", "2027")
        repository.update_user_details.assert_called_once_with(user)


def test_delete_user_passes_complete_dependency_graph_to_repository():
    with project_imports("flask_admin_backend"):
        from app.services.users import UserService

        repository = Mock()
        repository.find_by_id.return_value = user_record(5)
        repository.collect_user_delete_graph.return_value = ([11, 12], [21], [22, 23])
        repository.delete_user_graph.return_value = "deleted"
        assert UserService(repository).delete_user(5) == "deleted"
        repository.delete_user_graph.assert_called_once_with(5, [11, 12], [21], [22, 23])


def test_module_assignment_helpers_group_ids_and_names_in_input_order():
    with project_imports("flask_admin_backend"):
        from app.services.modules import ModuleService

        repository = Mock()
        repository.find_assignments.return_value = [
            SimpleNamespace(module_id=2, user_id=7, user_name="A"),
            SimpleNamespace(module_id=2, user_id=8, user_name="B"),
            SimpleNamespace(module_id=3, user_id=9, user_name="C"),
        ]
        repository.find_access_assignments.return_value = repository.find_assignments.return_value
        service = ModuleService(repository, Mock())
        assert service.get_module_assignments() == ({2: [7, 8], 3: [9]}, {2: ["A", "B"], 3: ["C"]})
        assert service.get_module_access_assignments() == ({2: [7, 8], 3: [9]}, {2: ["A", "B"], 3: ["C"]})


def test_module_page_data_builds_moderator_and_access_options():
    with project_imports("flask_admin_backend"):
        from app.services.modules import ModuleService

        module = module_record(2)
        repository = Mock()
        repository.find_all_with_counts.return_value = [module]
        repository.find_assignments.return_value = [SimpleNamespace(module_id=2, user_id=8, user_name="Mod")]
        repository.find_access_assignments.return_value = [SimpleNamespace(module_id=2, user_id=7, user_name="Student")]
        repository.find_program_assignments.return_value = [(2, "Security")]
        repository.find_program_options.return_value = ["Security", "Software Engineering"]
        users = Mock()
        users.get_moderator_users.return_value = [user_record(8, "MOD Name", moderator=True)]
        users.get_users.return_value = [user_record(7, "Student Name"), user_record(8, "MOD Name", moderator=True)]

        modules, moderators, programs = ModuleService(repository, users).get_module_page_data()
        populated = modules[0]
        assert populated.assigned_ids == [8]
        assert populated.access_ids == [7]
        assert populated.module_programs == ["Security"]
        assert populated.moderators[0].data_name == "mod name"
        assert populated.moderators[0].is_assigned is True
        assert [option.has_access for option in populated.access_users] == [True, False]
        assert moderators == users.get_moderator_users.return_value
        assert programs == ["Security", "Software Engineering"]


def test_module_program_validation_deduplicates_and_rejects_unknown_values():
    with project_imports("flask_admin_backend"):
        from app.services.modules import ModuleService

        repository = Mock()
        repository.find_program_options.return_value = ["Security", "Engineering"]
        service = ModuleService(repository, Mock())
        assert service._validate_programs([" Security ", "", None, "Security", "Engineering"]) == [
            "Security",
            "Engineering",
        ]
        with pytest.raises(ValueError, match="Select at least one"):
            service._validate_programs([])
        with pytest.raises(ValueError, match="not recognised"):
            service._validate_programs(["Unknown"])


def test_create_module_generates_unique_code_and_replaces_programs():
    with project_imports("flask_admin_backend"):
        from app.services.modules import ModuleService

        repository = Mock()
        repository.find_program_options.return_value = ["Security"]
        repository.module_code_exists.side_effect = [True, True, False]
        repository.insert_module.return_value = 44
        result = ModuleService(repository, Mock()).create_module("  Secure Software ", ["Security"])
        assert result == 44
        created = repository.insert_module.call_args.args[0]
        assert created.module_code == "SECURE3"
        assert created.module_name == "Secure Software"
        repository.replace_programs.assert_called_once_with(44, ["Security"])


def test_module_code_generation_handles_symbols_empty_prefix_and_length_limit():
    with project_imports("flask_admin_backend"):
        from app.services.modules import ModuleService

        service = ModuleService(Mock(), Mock())
        assert service._module_code_from_name("ICT-2216 secure") == "ICT2216"
        assert service._module_code_from_name("--- module") == "MOD"
        assert len(service._module_code_from_name("A" * 40)) == 32


def test_update_module_normalizes_fields_and_persists_programs():
    with project_imports("flask_admin_backend"):
        from app.services.modules import ModuleService

        module = module_record(3)
        repository = Mock()
        repository.find_program_options.return_value = ["Security"]
        repository.module_code_exists.return_value = False
        repository.find_by_id.return_value = module
        result = ModuleService(repository, Mock()).update_module(
            3, " ict 3000 ", " Updated   Module ", "line 1\r\nline 2", ["Security"]
        )
        assert result == 3
        assert module.module_code == "ICT 3000"
        assert module.module_name == "Updated Module"
        assert module.module_description == "line 1\nline 2"
        repository.update_module.assert_called_once_with(module)
        repository.replace_programs.assert_called_once_with(3, ["Security"])


def test_update_module_rejects_duplicate_code_and_missing_module():
    with project_imports("flask_admin_backend"):
        from app.services.modules import ModuleService

        repository = Mock()
        repository.find_program_options.return_value = ["Security"]
        repository.module_code_exists.return_value = True
        service = ModuleService(repository, Mock())
        with pytest.raises(ValueError, match="already uses"):
            service.update_module(1, "ICT", "Name", "", ["Security"])
        repository.module_code_exists.return_value = False
        repository.find_by_id.return_value = None
        with pytest.raises(ValueError, match="Module not found"):
            service.update_module(1, "ICT", "Name", "", ["Security"])


def test_module_assignments_and_delete_validate_records_and_forward_graphs():
    with project_imports("flask_admin_backend"):
        from app.services.modules import ModuleService

        repository = Mock()
        repository.find_by_id.return_value = module_record(1)
        repository.collect_module_delete_graph.return_value = ([10], [20, 21])
        users = Mock()
        users.get_moderator_users.return_value = [user_record(7, status="active", moderator=True)]
        users.get_users.return_value = [user_record(8, status="active")]
        service = ModuleService(repository, users)

        service.update_module_moderators(1, [7])
        moderator_assignment = repository.replace_moderators.call_args.args[1][0]
        assert (moderator_assignment.module_id, moderator_assignment.user_id) == (1, 7)
        service.update_module_access_users(1, [8])
        access_assignment = repository.replace_access_users.call_args.args[1][0]
        assert (access_assignment.module_id, access_assignment.user_id) == (1, 8)
        service.delete_module(1)
        repository.delete_module_graph.assert_called_once_with(1, [10], [20, 21])

        with pytest.raises(ValueError, match="active moderator"):
            service.update_module_moderators(1, [99])
        with pytest.raises(ValueError, match="Only active users"):
            service.update_module_access_users(1, [99])


def test_admin_profile_update_validates_uniqueness_and_mutates_record():
    with project_imports("flask_admin_backend"):
        from app.services.account import AccountService

        admin = admin_record()
        repository = Mock()
        repository.name_exists_for_other_admin.return_value = False
        repository.email_exists_for_other_admin.return_value = False
        repository.find_by_id.return_value = admin
        updated = AccountService(repository).update_admin_profile_details(
            1, " Updated   Admin ", " UPDATED@EXAMPLE.COM "
        )
        assert updated is admin
        assert (admin.admin_name, admin.admin_email) == ("Updated Admin", "updated@example.com")
        repository.update_profile.assert_called_once_with(admin)


@pytest.mark.parametrize(
    ("name_duplicate", "email_duplicate", "message"),
    [(True, False, "name"), (False, True, "email")],
)
def test_admin_profile_update_rejects_duplicate_identity(name_duplicate, email_duplicate, message):
    with project_imports("flask_admin_backend"):
        from app.services.account import AccountService

        repository = Mock()
        repository.name_exists_for_other_admin.return_value = name_duplicate
        repository.email_exists_for_other_admin.return_value = email_duplicate
        with pytest.raises(ValueError, match=message):
            AccountService(repository).update_admin_profile_details(1, "Admin", "admin@example.com")


def test_admin_password_change_checks_current_password_confirmation_and_hashes_new_value():
    with project_imports("flask_admin_backend"):
        from app.security import hash_password, verify_password
        from app.services.account import AccountService

        admin = admin_record(password_hash=hash_password("old-password"))
        repository = Mock()
        repository.find_by_id.return_value = admin
        service = AccountService(repository)

        with pytest.raises(ValueError, match="Current password is incorrect"):
            service.change_admin_password(1, "wrong", "NewPassword1!", "NewPassword1!")
        with pytest.raises(ValueError, match="do not match"):
            service.change_admin_password(1, "old-password", "NewPassword1!", "different")

        result = service.change_admin_password(1, "old-password", "NewPassword1!", "NewPassword1!")
        assert result is admin
        assert verify_password(admin.admin_password, "NewPassword1!") is True
        repository.update_password.assert_called_once_with(admin)


def test_dashboard_service_returns_repository_statistics_unchanged():
    with project_imports("flask_admin_backend"):
        from app.services.dashboard import DashboardService

        repository = Mock()
        repository.get_stats.return_value = {"modules": 3}
        assert DashboardService(repository).get_dashboard_stats() == {"modules": 3}
