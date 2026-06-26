from .. import access_control
from ..dao.report_repository import ReportRepository
from ..security_utils.validation import normalize_text
from .modules import module_service


class ReportService:
    def __init__(self, report_repository=None):
        self.report_repository = report_repository or ReportRepository()

    def submit_report(self, target_type, target_id, reporter_id, reason):
        if target_type not in {"thread", "comment"}:
            return "invalid"
        try:
            reason = normalize_text(reason, "Report reason", 512, multiline=True)
        except ValueError:
            return "invalid"

        target = self.report_repository.find_target_context(target_type, target_id)
        if target is None:
            return "not_found"
        if not access_control.can_access_module(module_service, target["module_id"], reporter_id):
            return "forbidden"
        if self.report_repository.pending_report_exists(target_type, target_id, reporter_id):
            return "duplicate"
        self.report_repository.insert_report(target_type, target_id, reporter_id, reason)
        return "created"

    def get_reports_for_moderator(self, moderator_id):
        rows = self.report_repository.find_pending_for_moderator(moderator_id)
        return [self._prepare_moderator_report(row) for row in rows]

    def get_report_groups_for_moderator(self, moderator_id):
        reports = self.get_reports_for_moderator(moderator_id)
        modules = []
        module_lookup = {}
        for report in reports:
            module = module_lookup.get(report["module_id"])
            if module is None:
                module = {
                    "id": report["module_id"],
                    "name": report["module_name"],
                    "topics": [],
                    "_topic_lookup": {},
                }
                module_lookup[report["module_id"]] = module
                modules.append(module)
            topic = module["_topic_lookup"].get(report["topic_id"])
            if topic is None:
                topic = {
                    "id": report["topic_id"],
                    "name": report["topic_name"],
                    "reports": [],
                }
                module["_topic_lookup"][report["topic_id"]] = topic
                module["topics"].append(topic)
            topic["reports"].append(report)
        for module in modules:
            module.pop("_topic_lookup", None)
        return modules

    def get_report_target_for_moderator(self, report_id, moderator_id, target_type=None):
        return self.report_repository.find_target_for_moderator(report_id, moderator_id, target_type)

    def hide_reported_comment(self, report_id, moderator_id):
        report = self.get_report_target_for_moderator(report_id, moderator_id, "comment")
        if report is None:
            return "not_found"
        if report["target_type"] != "comment":
            return "invalid_target"
        self.report_repository.hide_reported_comment(int(report["target_id"]), moderator_id)
        return "hidden"

    def delete_reported_comment(self, report_id, moderator_id):
        report = self.get_report_target_for_moderator(report_id, moderator_id, "comment")
        if report is None:
            return "not_found"
        if report["target_type"] != "comment":
            return "invalid_target"
        self.report_repository.delete_reported_comment(int(report["target_id"]), moderator_id)
        return "deleted"

    def delete_reported_thread(self, report_id, moderator_id):
        report = self.get_report_target_for_moderator(report_id, moderator_id, "thread")
        if report is None:
            return "not_found"
        if report["target_type"] != "thread":
            return "invalid_target"
        self.report_repository.delete_reported_thread(int(report["target_id"]), moderator_id)
        return "deleted"

    def dismiss_report(self, report_id, moderator_id):
        report = self.get_report_target_for_moderator(report_id, moderator_id)
        if report is None:
            return "not_found"
        self.report_repository.mark_report_dismissed(report, moderator_id)
        return "dismissed"

    def _prepare_moderator_report(self, report):
        is_thread = report["target_type"] == "thread"
        is_deleted_comment = bool(report["comment_is_deleted"])
        report["is_thread"] = is_thread
        report["is_comment"] = not is_thread
        report["target_label"] = "Thread" if is_thread else "Comment"
        report["can_hide_comment"] = (not is_thread) and (not is_deleted_comment)
        report["content_text"] = (
            "[deleted]"
            if is_deleted_comment
            else self._truncate(report["content_preview"] or "[content unavailable]", 220)
        )
        return report

    def _truncate(self, value, length):
        return value if len(value) <= length else value[:length].rstrip() + "..."


report_service = ReportService()
