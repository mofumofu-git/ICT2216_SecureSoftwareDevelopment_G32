from __future__ import annotations

import pytest

from support import project_imports


BACKEND_PROJECTS = ("flask_admin_backend", "flask_discussion_backend")
VALIDATION_PROJECTS = BACKEND_PROJECTS + ("flask_discussion_frontend",)


@pytest.mark.parametrize("project", VALIDATION_PROJECTS)
def test_normalize_text_trims_and_collapses_single_line_whitespace(project):
    with project_imports(project):
        from app.security_utils.validation import normalize_text

        assert normalize_text("  Alpha\t beta\r\n gamma  ", "Title", 50) == "Alpha beta gamma"


@pytest.mark.parametrize("project", VALIDATION_PROJECTS)
def test_normalize_text_preserves_normalized_multiline_content(project):
    with project_imports(project):
        from app.security_utils.validation import normalize_text

        assert normalize_text("  first\r\nsecond\rthird  ", "Body", 50, multiline=True) == "first\nsecond\nthird"


@pytest.mark.parametrize("project", VALIDATION_PROJECTS)
def test_normalize_text_supports_optional_empty_values(project):
    with project_imports(project):
        from app.security_utils.validation import normalize_text

        assert normalize_text(None, "Description", 20, required=False) == ""
        assert normalize_text("   ", "Description", 20, required=False) == ""


@pytest.mark.parametrize("project", VALIDATION_PROJECTS)
@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("   ", "Field is required"),
        ("bad\x00value", "Field contains unsupported characters"),
        ("123456", "Field must be 5 characters or fewer"),
    ],
)
def test_normalize_text_rejects_invalid_input(project, value, message):
    with project_imports(project):
        from app.security_utils.validation import normalize_text

        with pytest.raises(ValueError, match=message):
            normalize_text(value, "Field", 5)


@pytest.mark.parametrize("project", BACKEND_PROJECTS)
def test_normalize_email_lowercases_and_validates_boundaries(project):
    with project_imports(project):
        from app.security_utils.validation import normalize_email

        assert normalize_email("  Student@Example.COM ") == "student@example.com"
        for invalid in ("plain-address", "@example.com", "person@"):
            with pytest.raises(ValueError, match="valid email"):
                normalize_email(invalid)


@pytest.mark.parametrize("project", BACKEND_PROJECTS)
def test_validate_password_accepts_boundaries_and_rejects_invalid_values(project):
    with project_imports(project):
        from app.security_utils.validation import validate_password

        assert validate_password("Aa1!aaaa") is None
        assert validate_password("Aa1!" + ("a" * 60)) is None
        cases = [
            ("", "Password is required"),
            ("a" * 7, "at least 8"),
            ("a" * 65, "64 characters or fewer"),
            ("password\x7f", "unsupported characters"),
            ("alllowercase1!", "uppercase letter"),
            ("ALLUPPERCASE1!", "lowercase letter"),
            ("NoNumber!", "one number"),
            ("NoSpecial1", "special character"),
        ]
        for password, message in cases:
            with pytest.raises(ValueError, match=message):
                validate_password(password)


@pytest.mark.parametrize("project", ("flask_discussion_backend", "flask_discussion_frontend"))
def test_normalize_search_query_returns_none_for_blank_and_normalizes_text(project):
    with project_imports(project):
        from app.security_utils.validation import normalize_search_query

        assert normalize_search_query(None) is None
        assert normalize_search_query("  secure\t software ") == "secure software"
        with pytest.raises(ValueError, match="100 characters or fewer"):
            normalize_search_query("x" * 101)


def test_sql_like_contains_escapes_all_like_metacharacters():
    with project_imports("flask_discussion_backend"):
        from app.security_utils.validation import sql_like_contains

        assert sql_like_contains(r"50%_done\today") == r"%50\%\_done\\today%"


@pytest.mark.parametrize("project", BACKEND_PROJECTS)
def test_password_hash_round_trip_and_false_inputs(project):
    with project_imports(project):
        from app.security import hash_password, verify_password

        password_hash = hash_password("correct horse battery staple")
        assert password_hash != "correct horse battery staple"
        assert verify_password(password_hash, "correct horse battery staple") is True
        assert verify_password(password_hash, "wrong") is False
        assert verify_password("", "password") is False
        assert verify_password(password_hash, "") is False


def test_discussion_record_mixin_builds_models_and_ignores_extra_columns():
    with project_imports("flask_discussion_backend"):
        from app.models import Thread

        thread = Thread.from_row({"id": 7, "title": "Question", "extra": "ignored"})
        assert isinstance(thread, Thread)
        assert thread.id == 7
        assert thread.title == "Question"
        assert thread.body == ""
        assert Thread.from_row(None) is None


def test_discussion_record_mixin_mapping_helpers_behave_consistently():
    with project_imports("flask_discussion_backend"):
        from app.models import Comment

        comment = Comment(id=3, body="Original")
        assert comment["body"] == "Original"
        comment["body"] = "Updated"
        assert comment.get("body") == "Updated"
        assert comment.get("missing", "fallback") == "fallback"
        assert comment.pop("body") == "Updated"


def test_discussion_record_mixin_pop_returns_default_after_field_was_removed():
    with project_imports("flask_discussion_backend"):
        from app.models import Comment

        comment = Comment(body="Updated")
        assert comment.pop("body") == "Updated"
        assert comment.pop("body", "already removed") == "already removed"


def test_discussion_comment_children_use_independent_default_lists():
    with project_imports("flask_discussion_backend"):
        from app.models import Comment

        first = Comment()
        second = Comment()
        first.children.append(Comment(id=2))
        assert second.children == []


def test_admin_module_assignment_properties_reflect_current_lists():
    with project_imports("flask_admin_backend"):
        from app.models import Module

        module = Module(module_id=1, module_code="ICT", module_name="Test")
        assert module.has_assigned_moderators is False
        assert module.has_access_users is False
        module.assigned_names.append("Moderator")
        module.access_names.append("Student")
        assert module.has_assigned_moderators is True
        assert module.has_access_users is True


def test_access_control_normalizes_ids_and_assigns_roles():
    with project_imports("flask_discussion_backend"):
        from app import access_control

        assert access_control.normalize_principal_id("7") == 7
        for invalid in (None, "", "abc", 0, -1):
            assert access_control.normalize_principal_id(invalid) is None
        assert access_control.discussion_role_for_user({"is_moderator": 1}) == "moderator"
        assert access_control.discussion_role_for_user({"is_moderator": 0}) == "student"
        assert access_control.is_discussion_role("student") is True
        assert access_control.is_discussion_role("moderator") is True
        assert access_control.is_discussion_role("administrator") is False


class AccessModuleService:
    def __init__(self, access=(), moderators=()):
        self.access = set(access)
        self.moderators = set(moderators)

    def user_has_module_access(self, module_id, user_id):
        return (module_id, user_id) in self.access

    def is_module_moderator(self, module_id, user_id):
        return (module_id, user_id) in self.moderators


def test_access_control_requires_access_before_moderator_rights():
    with project_imports("flask_discussion_backend"):
        from app import access_control

        service = AccessModuleService(moderators={(10, 4)})
        assert access_control.can_moderate_module(service, 10, 4) is False
        service.access.add((10, 4))
        assert access_control.can_access_module(service, "10", "4") is True
        assert access_control.can_moderate_module(service, "10", "4") is True
        assert access_control.can_access_module(service, "bad", 4) is False


def test_access_control_ownership_management_and_deletion_rules():
    with project_imports("flask_discussion_backend"):
        from app import access_control

        record = {"module_id": 10, "author_id": 7}
        service = AccessModuleService(access={(10, 7), (10, 9)}, moderators={(10, 9)})
        assert access_control.owns_record(record, 7, "author_id") is True
        assert access_control.owns_record(record, 8, "author_id") is False
        assert access_control.owns_record({}, 7, "author_id") is False
        assert access_control.can_manage_owned_content(service, record, 7, "author_id") is True
        assert access_control.can_manage_owned_content(service, record, 9, "author_id") is False
        assert access_control.can_delete_content(service, record, 7, "author_id") is True
        assert access_control.can_delete_content(service, record, 9, "author_id") is True
        assert access_control.can_delete_content(service, {"module_id": "bad"}, 9, "author_id") is False
