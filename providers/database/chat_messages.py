from providers.database.connection import get_connection

def add_message(user_id: int, content: str, sent_at: str) -> int:
    conn = get_connection()
    with conn:
        cursor = conn.execute(
            "INSERT INTO chat_messages (user_id, content, sent_at) "
            "VALUES (?, ?, ?)",
            (user_id, content, sent_at),
        )
    return cursor.lastrowid

def get_message_by_id(message_id: int) -> dict | None:
    row = get_connection().execute(
        """
        SELECT m.id, m.user_id, m.content, m.sent_at, u.name, u.avatar_url
        FROM chat_messages m
        JOIN users u ON u.id = m.user_id
        WHERE m.id = ?
        """,
        (message_id,),
    ).fetchone()
    return dict(row) if row else None

def update_message(message_id: int, user_id: int, content: str) -> bool:
    conn = get_connection()
    with conn:
        cursor = conn.execute(
            "UPDATE chat_messages SET content = ? WHERE id = ? AND user_id = ?",
            (content, message_id, user_id),
        )
    return cursor.rowcount > 0

def delete_message(message_id: int, user_id: int | None = None) -> bool:
    conn = get_connection()
    if user_id is None:
        query = "DELETE FROM chat_messages WHERE id = ?"
        params = (message_id,)
    else:
        query = "DELETE FROM chat_messages WHERE id = ? AND user_id = ?"
        params = (message_id, user_id)

    with conn:
        cursor = conn.execute(query, params)
    return cursor.rowcount > 0

def get_recent_messages(limit: int = 50, before_id: int | None = None) -> list[dict]:
    conn = get_connection()
    params: list = []
    where = ""
    if before_id is not None:
        where = "WHERE (m.sent_at, m.id) < (SELECT sent_at, id FROM chat_messages WHERE id = ?)"
        params.append(before_id)
    params.append(limit)

    rows = conn.execute(
        f"""
        SELECT m.id, m.user_id, m.content, m.sent_at, u.name, u.avatar_url
        FROM chat_messages m
        JOIN users u ON u.id = m.user_id
        {where}
        ORDER BY m.sent_at DESC, m.id DESC
        LIMIT ?
        """,
        params,
    ).fetchall()

    return [dict(r) for r in reversed(rows)]
