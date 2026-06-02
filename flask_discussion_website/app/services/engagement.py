from ..db import get_db


def cast_like(target_type, target_id, voter_id):
    if target_type not in {"thread", "comment"}:
        raise ValueError("Invalid vote target.")

    target_table = "threads" if target_type == "thread" else "comments"
    target_pk = "thread_id" if target_type == "thread" else "comment_id"

    db = get_db()
    try:
        with db.cursor() as cursor:
            cursor.execute(
                f"SELECT user_id FROM {target_table} WHERE {target_pk} = %s",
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
                """
                SELECT vote
                FROM user_votes
                WHERE user_id = %s AND target_type = %s AND target_id = %s
                """,
                (voter_id, target_type, target_id),
            )
            existing_vote = cursor.fetchone()
            old_vote = int(existing_vote["vote"]) if existing_vote else 0

            if old_vote == 1:
                new_vote = 0
                like_delta = -1
                point_delta = -1
                cursor.execute(
                    """
                    DELETE FROM user_votes
                    WHERE user_id = %s AND target_type = %s AND target_id = %s
                    """,
                    (voter_id, target_type, target_id),
                )
            else:
                new_vote = 1
                like_delta = 1
                point_delta = 1

                if old_vote == -1:
                    point_delta = 2
                    cursor.execute(
                        """
                        UPDATE user_votes
                        SET vote = 1
                        WHERE user_id = %s AND target_type = %s AND target_id = %s
                        """,
                        (voter_id, target_type, target_id),
                    )
                    cursor.execute(
                        f"""
                        UPDATE {target_table}
                        SET dislikes_count = GREATEST(CAST(dislikes_count AS SIGNED) - 1, 0)
                        WHERE {target_pk} = %s
                        """,
                        (target_id,),
                    )
                else:
                    cursor.execute(
                        """
                        INSERT INTO user_votes (user_id, target_type, target_id, vote)
                        VALUES (%s, %s, %s, 1)
                        """,
                        (voter_id, target_type, target_id),
                    )

            cursor.execute(
                f"""
                UPDATE {target_table}
                SET likes_count = GREATEST(CAST(likes_count AS SIGNED) + %s, 0)
                WHERE {target_pk} = %s
                """,
                (like_delta, target_id),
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
