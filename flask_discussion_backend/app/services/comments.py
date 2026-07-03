from .. import access_control
from ..dao.comment_repository import CommentRepository
from ..dao.thread_repository import ThreadRepository
from ..dao.user_repository import UserRepository
from ..models import Comment
from ..security_utils.validation import normalize_text
from .modules import module_service


class CommentService:
    def __init__(self, comment_repository=None, thread_repository=None, user_repository=None):
        self.comment_repository = comment_repository or CommentRepository()
        self.thread_repository = thread_repository or ThreadRepository()
        self.user_repository = user_repository or UserRepository()

    def get_comments(self, thread_id, viewer_id=None):
        thread = self.thread_repository.find_by_id(thread_id)
        if (
            thread is None
            or viewer_id is None
            or not access_control.can_access_module(module_service, thread["module_id"], viewer_id)
        ):
            return [], 0
        rows = self.comment_repository.find_by_thread(thread_id, viewer_id)
        for row in rows:
            row["children"] = []
            if row["is_deleted"]:
                row["author"] = "[deleted]"
                row["body"] = "This comment has been removed"
            row["author_initial"] = self._initial(row["author"])
            row["comment_class"] = "comment comment-deleted" if row["is_deleted"] else "comment"
            row["avatar_class"] = "thread-avatar thread-avatar--deleted" if row["is_deleted"] else "thread-avatar"
            row["author_class"] = "comment-author comment-author--deleted" if row["is_deleted"] else "comment-author"
            row["body_class"] = "comment-body comment-body--deleted" if row["is_deleted"] else "comment-body"

        by_id = {int(row["id"]): row for row in rows}
        roots = []
        for row in rows:
            parent_id = int(row["reply_comment_id"] or 0)
            parent = by_id.get(parent_id)
            if parent is None:
                roots.append(row)
            else:
                parent["children"].append(row)
        return roots, len(rows)

    def has_best_answer(self, comments):
        for comment in comments:
            if comment["is_best_answer"]:
                return True
            if self.has_best_answer(comment["children"]):
                return True
        return False

    def create_comment(self, thread_id, user_id, body, reply_to_id=0):
        thread = self.thread_repository.find_by_id(thread_id)
        if thread is None:
            return "not_found"
        if not access_control.can_access_module(module_service, thread["module_id"], user_id):
            return "forbidden"
        try:
            body = normalize_text(body, "Comment", 2048, multiline=True)
        except ValueError:
            return "invalid"
        if reply_to_id and not self.comment_belongs_to_thread(reply_to_id, thread_id):
            return "invalid"

        comment = Comment(
            thread_id=thread_id,
            user_id=user_id,
            body=body,
            reply_comment_id=reply_to_id or None,
        )
        comment_id = self.comment_repository.insert(comment)
        self.user_repository.add_points(user_id, 1)
        return comment_id

    def comment_belongs_to_thread(self, comment_id, thread_id):
        return self.comment_repository.belongs_to_thread(comment_id, thread_id)

    def get_comment_context(self, comment_id):
        return self.comment_repository.find_context(comment_id)

    def hide_comment(self, comment_id, moderator_id):
        context = self.get_comment_context(comment_id)
        if context is None:
            return "not_found"
        if not access_control.can_moderate_module(module_service, context["module_id"], moderator_id):
            return "forbidden"
        self.comment_repository.hide(comment_id)
        return "hidden"

    def update_comment(self, comment_id, user_id, body):
        context = self.get_comment_context(comment_id)
        if context is None:
            return "not_found"
        try:
            body = normalize_text(body, "Comment", 2048, multiline=True)
        except ValueError:
            return "invalid"
        if int(context["is_deleted"]) == 1:
            return "forbidden"
        if not access_control.can_manage_owned_content(module_service, context, user_id, "user_id"):
            return "forbidden"
        comment = Comment(id=comment_id, body=body)
        self.comment_repository.update(comment)
        return "updated"

    def delete_comment(self, comment_id, actor_id):
        context = self.get_comment_context(comment_id)
        if context is None:
            return "not_found"
        if not access_control.can_delete_content(module_service, context, actor_id, "user_id"):
            return "forbidden"
        self.comment_repository.delete_with_reports(comment_id, actor_id)
        return "deleted"

    def select_best_answer(self, thread_id, comment_id, actor_id):
        thread = self.thread_repository.find_by_id(thread_id)
        if thread is None:
            return "not_found"
        if not access_control.can_access_module(module_service, thread["module_id"], actor_id):
            return "forbidden"
        if not access_control.owns_record(thread, actor_id, "author_id"):
            return "forbidden"

        context = self.get_comment_context(comment_id)
        if context is None or int(context["thread_id"]) != int(thread_id) or context["is_deleted"]:
            return "not_found"

        current_best = self.comment_repository.find_best_answer_for_thread(thread_id)
        if current_best is not None:
            return "already_selected"
        self.comment_repository.select_best_answer(
            thread_id,
            comment_id,
            actor_id,
            context["user_id"],
        )
        return "selected"

    def _initial(self, value):
        return (value or "U").strip()[:1].upper() or "U"


comment_service = CommentService()
