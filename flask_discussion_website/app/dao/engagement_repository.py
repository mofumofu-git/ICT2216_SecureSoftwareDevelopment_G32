from ..db import db_helper


class EngagementRepository:
    def toggle_like(self, target_type, target_id, voter_id):
        if target_type not in {"thread", "comment"}:
            raise ValueError("Invalid vote target.")
        target_table = "threads" if target_type == "thread" else "comments"
        target_pk = "thread_id" if target_type == "thread" else "comment_id"
        like_table = "thread_likes" if target_type == "thread" else "comment_likes"

        db = db_helper.get_db()
        try:
            with db.cursor() as cursor:
                cursor.execute(
                    f"""
                    SELECT user_id
                    FROM {target_table}
                    WHERE {target_pk} = %s
                      AND is_deleted = 0
                    """,
                    (target_id,),
                )
                target = cursor.fetchone()
                if target is None:
                    db.rollback()
                    return "not_found"

                author_id = int(target["user_id"])
                if author_id == int(voter_id):
                    db.rollback()
                    return "self_vote"

                cursor.execute(
                    f"""
                    SELECT 1
                    FROM {like_table}
                    WHERE user_id = %s AND {target_pk} = %s
                    """,
                    (voter_id, target_id),
                )
                existing_like = cursor.fetchone()

                if existing_like:
                    new_vote = 0
                    point_delta = -1
                    cursor.execute(
                        f"DELETE FROM {like_table} WHERE user_id = %s AND {target_pk} = %s",
                        (voter_id, target_id),
                    )
                else:
                    new_vote = 1
                    point_delta = 1
                    cursor.execute(
                        f"INSERT INTO {like_table} (user_id, {target_pk}) VALUES (%s, %s)",
                        (voter_id, target_id),
                    )
                cursor.execute(
                    """
                    UPDATE users
                    SET points_count = GREATEST(CAST(points_count AS SIGNED) + %s, 0)
                    WHERE user_id = %s
                    """,
                    (point_delta, author_id),
                )

            db.commit()
            return "liked" if new_vote == 1 else "removed"
        except Exception:
            db.rollback()
            raise
