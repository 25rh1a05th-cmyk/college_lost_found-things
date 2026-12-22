
import bcrypt
from database.connection import get_connection


# CREATE ACCOUNT
def register_user(name, email, password):

    connection = get_connection()
    cursor = connection.cursor()

    try:
        hashed_password = bcrypt.hashpw(
            password.encode("utf-8"),
            bcrypt.gensalt()
        )

        cursor.execute(
            """
            INSERT INTO users (name, email, password)
            VALUES (?, ?, ?)
            """,
            (name, email.lower(), hashed_password.decode("utf-8"))
        )

        connection.commit()
        return True, "Account created successfully!"

    except Exception as error:
        if "UNIQUE constraint failed" in str(error):
            return False, "Email already registered!"
        return False, "Registration failed. Please try again."

    finally:
        connection.close()


# LOGIN
def login_user(email, password):

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "SELECT * FROM users WHERE email = ?",
            (email.lower(),)
        )

        user = cursor.fetchone()

        if user is None:
            return False, None

        if bcrypt.checkpw(
            password.encode("utf-8"),
            user["password"].encode("utf-8")
        ):
            return True, {
                "name": user["name"],
                "email": user["email"]
            }

        return False, None

    finally:
        connection.close()
