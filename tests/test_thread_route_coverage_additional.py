from __future__ import annotations

import importlib
from unittest.mock import Mock, patch

import pytest
from werkzeug.exceptions import BadRequest, Forbidden, NotFound

from support import project_imports


THREAD_LOOKUP_VIEWS = (
    ("delete_thread_route", (10,), {}),
    ("edit_thread_route", (10,), {"thread_title": "Title", "thread_body": "Body"}),
    ("hide_comment_route", (10, 20), {}),
    ("delete_comment_route", (10, 20), {}),
    ("edit_comment_route", (10, 20), {"comment_body": "Comment"}),
    ("like", (10,), {"target_type": "thread", "target_id": "10"}),
    (
        "report",
        (10,),
        {"target_type": "thread", "target_id": "10", "reason": "Reason"},
    ),
    ("select_best_answer", (10, 20), {}),
)


@pytest.mark.parametrize("view_name,args,data", THREAD_LOOKUP_VIEWS)
@pytest.mark.parametrize("status,exception", (("not_found", NotFound), ("forbidden", Forbidden)))
def test_thread_mutations_map_thread_lookup_failures(view_name, args, data, status, exception):
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.threads")
        flask_app = app.create_app()
        threads = Mock()
        threads.get_thread_for_user.return_value = (status, None)
        comments = Mock()
        comments.comment_belongs_to_thread.return_value = True
        with flask_app.test_request_context("/mutation", method="POST", data=data), patch.object(
            route, "current_user", return_value={"id": 7}
        ), patch.object(route, "thread_service", threads), patch.object(
            route, "comment_service", comments
        ), pytest.raises(exception):
            getattr(route, view_name).__wrapped__(*args)


@pytest.mark.parametrize("status,exception", (("not_found", NotFound), ("forbidden", Forbidden)))
def test_thread_page_maps_lookup_failures(status, exception):
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.threads")
        flask_app = app.create_app()
        threads = Mock()
        threads.get_thread_page_data.return_value = (status, None)
        with flask_app.test_request_context("/thread/10"), patch.object(
            route, "current_user", return_value={"id": 7}
        ), patch.object(route, "thread_service", threads), pytest.raises(exception):
            route.thread.__wrapped__(10)


@pytest.mark.parametrize(
    "view_name,args,data,service_name,method_name,expected_suffix",
    (
        ("delete_thread_route", (10,), {}, "thread_service", "delete_thread", "/topics/3/threads"),
        (
            "edit_thread_route",
            (10,),
            {"thread_title": " Updated ", "thread_body": " Body "},
            "thread_service",
            "update_thread",
            "/thread/10",
        ),
        ("hide_comment_route", (10, 20), {}, "comment_service", "hide_comment", "/thread/10#comment-20"),
        ("delete_comment_route", (10, 20), {}, "comment_service", "delete_comment", "/thread/10#replies"),
        (
            "edit_comment_route",
            (10, 20),
            {"comment_body": " Updated comment "},
            "comment_service",
            "update_comment",
            "/thread/10#comment-20",
        ),
        (
            "like",
            (10,),
            {"target_type": "thread", "target_id": "10"},
            "engagement_service",
            "cast_like",
            "/thread/10#replies",
        ),
        (
            "like",
            (10,),
            {"target_type": "comment", "target_id": "20"},
            "engagement_service",
            "cast_like",
            "/thread/10#comment-20",
        ),
        (
            "report",
            (10,),
            {"target_type": "thread", "target_id": "10", "reason": " Reason "},
            "report_service",
            "submit_report",
            "/thread/10#replies",
        ),
        (
            "report",
            (10,),
            {"target_type": "comment", "target_id": "20", "reason": " Reason "},
            "report_service",
            "submit_report",
            "/thread/10#comment-20",
        ),
        (
            "select_best_answer",
            (10, 20),
            {},
            "comment_service",
            "select_best_answer",
            "/thread/10#comment-20",
        ),
    ),
)
def test_thread_mutation_successes_redirect_to_expected_anchor(
    view_name, args, data, service_name, method_name, expected_suffix
):
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.threads")
        flask_app = app.create_app()
        threads = Mock()
        threads.get_thread_for_user.return_value = ("ok", {"topic_id": 3})
        comments = Mock()
        comments.comment_belongs_to_thread.return_value = True
        engagement = Mock()
        reports = Mock()
        services = {
            "thread_service": threads,
            "comment_service": comments,
            "engagement_service": engagement,
            "report_service": reports,
        }
        getattr(services[service_name], method_name).return_value = "success"

        with flask_app.test_request_context("/mutation", method="POST", data=data), patch.object(
            route, "current_user", return_value={"id": 7}
        ), patch.object(route, "thread_service", threads), patch.object(
            route, "comment_service", comments
        ), patch.object(route, "engagement_service", engagement), patch.object(
            route, "report_service", reports
        ):
            response = getattr(route, view_name).__wrapped__(*args)

        assert response.status_code == 302
        assert response.location.endswith(expected_suffix)
        getattr(services[service_name], method_name).assert_called_once()


@pytest.mark.parametrize("view_name", ("hide_comment_route", "delete_comment_route", "edit_comment_route"))
def test_comment_mutations_reject_comment_from_another_thread(view_name):
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.threads")
        flask_app = app.create_app()
        threads = Mock()
        threads.get_thread_for_user.return_value = ("ok", {"topic_id": 3})
        comments = Mock()
        comments.comment_belongs_to_thread.return_value = False
        with flask_app.test_request_context(
            "/mutation", method="POST", data={"comment_body": "Comment"}
        ), patch.object(route, "current_user", return_value={"id": 7}), patch.object(
            route, "thread_service", threads
        ), patch.object(route, "comment_service", comments), pytest.raises(NotFound):
            getattr(route, view_name).__wrapped__(10, 20)


@pytest.mark.parametrize("result,exception", (("not_found", NotFound), ("forbidden", Forbidden), ("invalid", BadRequest)))
def test_new_comment_maps_service_results(result, exception):
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.threads")
        flask_app = app.create_app()
        threads = Mock()
        threads.get_thread_page_data.return_value = (
            "ok",
            {"thread": {}, "can_moderate_thread": False, "can_select_best_answer": False},
        )
        comments = Mock()
        comments.create_comment.return_value = result
        with flask_app.test_request_context(
            "/thread/10", method="POST", data={"body": "Comment", "reply_to_id": "0"}
        ), patch.object(route, "current_user", return_value={"id": 7}), patch.object(
            route, "thread_service", threads
        ), patch.object(route, "comment_service", comments), pytest.raises(exception):
            route.thread.__wrapped__(10)


def test_thread_page_renders_comment_validation_error_without_calling_create():
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.threads")
        flask_app = app.create_app()
        threads = Mock()
        threads.get_thread_page_data.return_value = (
            "ok",
            {"thread": {}, "can_moderate_thread": False, "can_select_best_answer": False},
        )
        comments = Mock()
        comments.get_comments.return_value = ([], 0)
        comments.has_best_answer.return_value = False
        with flask_app.test_request_context(
            "/thread/10", method="POST", data={"body": "", "reply_to_id": "0"}
        ), patch.object(route, "current_user", return_value={"id": 7}), patch.object(
            route, "thread_service", threads
        ), patch.object(route, "comment_service", comments), patch.object(
            route, "render_template", side_effect=lambda name, **context: (name, context)
        ):
            _, context = route.thread.__wrapped__(10)

        assert context["error"].startswith("Comment is required")
        comments.create_comment.assert_not_called()


def test_like_report_and_edit_validation_rejects_invalid_cross_thread_inputs():
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.threads")
        flask_app = app.create_app()
        threads = Mock()
        threads.get_thread_for_user.return_value = ("ok", {"topic_id": 3})
        comments = Mock()
        comments.comment_belongs_to_thread.return_value = False

        cases = (
            ("like", (10,), {"target_type": "user", "target_id": "1"}),
            ("like", (10,), {"target_type": "thread", "target_id": "11"}),
            ("like", (10,), {"target_type": "comment", "target_id": "20"}),
            ("report", (10,), {"target_type": "thread", "target_id": "10", "reason": ""}),
            ("report", (10,), {"target_type": "thread", "target_id": "11", "reason": "Reason"}),
            ("report", (10,), {"target_type": "comment", "target_id": "20", "reason": "Reason"}),
            ("edit_comment_route", (10, 20), {"comment_body": ""}),
        )
        for view_name, args, data in cases:
            comments.comment_belongs_to_thread.return_value = view_name == "edit_comment_route"
            with flask_app.test_request_context("/mutation", method="POST", data=data), patch.object(
                route, "current_user", return_value={"id": 7}
            ), patch.object(route, "thread_service", threads), patch.object(
                route, "comment_service", comments
            ), pytest.raises(BadRequest):
                getattr(route, view_name).__wrapped__(*args)


def test_form_int_rejects_non_numeric_values():
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.threads")
        flask_app = app.create_app()
        with flask_app.test_request_context("/", method="POST", data={"target_id": "bad"}), pytest.raises(
            BadRequest
        ):
            route._form_int("target_id")


@pytest.mark.parametrize(
    "view_name,args,method_name,result,exception",
    (
        ("edit_thread_route", (10,), "update_thread", "forbidden", Forbidden),
        ("hide_comment_route", (10, 20), "hide_comment", "forbidden", Forbidden),
        ("delete_comment_route", (10, 20), "delete_comment", "not_found", NotFound),
        ("edit_comment_route", (10, 20), "update_comment", "forbidden", Forbidden),
        ("edit_comment_route", (10, 20), "update_comment", "not_found", NotFound),
        ("select_best_answer", (10, 20), "select_best_answer", "not_found", NotFound),
        ("select_best_answer", (10, 20), "select_best_answer", "forbidden", Forbidden),
    ),
)
def test_remaining_thread_service_result_branches(
    view_name, args, method_name, result, exception
):
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.threads")
        flask_app = app.create_app()
        threads = Mock()
        threads.get_thread_for_user.return_value = ("ok", {"topic_id": 3})
        comments = Mock()
        comments.comment_belongs_to_thread.return_value = True
        target = threads if method_name == "update_thread" else comments
        getattr(target, method_name).return_value = result
        data = {"thread_title": "Title", "thread_body": "Body", "comment_body": "Comment"}
        with flask_app.test_request_context("/mutation", method="POST", data=data), patch.object(
            route, "current_user", return_value={"id": 7}
        ), patch.object(route, "thread_service", threads), patch.object(
            route, "comment_service", comments
        ), pytest.raises(exception):
            getattr(route, view_name).__wrapped__(*args)
