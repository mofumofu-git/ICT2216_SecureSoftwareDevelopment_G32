from ..db import fetch_all


def get_user_history(user_id):
    threads = fetch_all(
        """
        SELECT th.thread_id AS id, th.thread_name AS title,
               th.thread_contents AS body, th.created_at,
               (SELECT COUNT(*) FROM thread_likes tl WHERE tl.thread_id = th.thread_id) AS likes_count,
               0 AS dislikes_count,
               top.topic_id, top.topic_name,
               m.module_id, CONCAT(m.module_code, ' ', m.module_name) AS module_name,
               (SELECT COUNT(*) FROM comments c WHERE c.thread_id = th.thread_id AND c.is_deleted = 0) AS reply_count
        FROM threads th
        JOIN topics top ON top.topic_id = th.topic_id
        JOIN modules m ON m.module_id = top.module_id
        WHERE th.user_id = %s
          AND th.is_deleted = 0
        ORDER BY th.created_at DESC, th.thread_id DESC
        """,
        (user_id,),
    )

    comments = fetch_all(
        """
        SELECT c.comment_id AS id, c.comment_contents AS body,
               c.created_at, c.is_deleted,
               (SELECT COUNT(*) FROM comment_likes cl WHERE cl.comment_id = c.comment_id) AS likes_count,
               0 AS dislikes_count,
               th.thread_id, th.thread_name AS thread_title,
               top.topic_id, top.topic_name,
               m.module_id, CONCAT(m.module_code, ' ', m.module_name) AS module_name
        FROM comments c
        JOIN threads th ON th.thread_id = c.thread_id
        JOIN topics top ON top.topic_id = th.topic_id
        JOIN modules m ON m.module_id = top.module_id
        WHERE c.user_id = %s
        ORDER BY c.created_at DESC, c.comment_id DESC
        """,
        (user_id,),
    )

    for thread in threads:
        thread["body_preview"] = _truncate(thread["body"] or "", 180)

    for comment in comments:
        comment["is_deleted"] = bool(comment["is_deleted"])
        comment["body_preview"] = "[this comment has been hidden]" if comment["is_deleted"] else _truncate(comment["body"] or "", 180)
        comment["status_label"] = "Hidden" if comment["is_deleted"] else ""

    return threads, comments


def _truncate(value, length):
    return value if len(value) <= length else value[:length].rstrip() + "..."
