
import bcrypt
from database.connection import get_connection


def create_admin(username, password):

    conn = get_connection()
    cursor = conn.cursor()

    try:
        hashed_password = bcrypt.hashpw(
            password.encode("utf-8"),
            bcrypt.gensalt()
        )

        cursor.execute("""
            INSERT INTO admins (username, password)
            VALUES (?, ?)
        """, (
            username.strip().lower(),
            hashed_password.decode("utf-8")
        ))

        conn.commit()
        return True, "Admin created successfully!"

    except Exception as error:
        if "UNIQUE constraint failed" in str(error):
            return False, "Admin already exists!"

        return False, "Unable to create admin."

    finally:
        conn.close()


def admin_login(username, password):

    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            "SELECT * FROM admins WHERE username = ?",
            (username.strip().lower(),)
        )

        admin = cursor.fetchone()

        if admin is None:
            return False

        return bcrypt.checkpw(
            password.encode("utf-8"),
            admin["password"].encode("utf-8")
        )

    finally:
        conn.close()


def get_all_students():

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, name, email, created_at
        FROM users ORDER BY id DESC
    """)

    students = cursor.fetchall()
    conn.close()

    return students


def delete_report(report_id):

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        "DELETE FROM items WHERE id = ?",
        (report_id,)
    )

    conn.commit()
    deleted = cursor.rowcount
    conn.close()

    return deleted > 0
