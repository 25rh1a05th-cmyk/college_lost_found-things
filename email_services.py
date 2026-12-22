
import os
import requests
from dotenv import load_dotenv

load_dotenv()


def send_match_email(owner_email, lost_item, found_item):

    api_key = os.getenv("BREVO_API_KEY")
    sender_email = os.getenv("BREVO_SENDER_EMAIL")

    if not api_key or not sender_email:
        return False, "Brevo API settings are missing in .env"

    url = "https://api.brevo.com/v3/smtp/email"

    headers = {
        "accept": "application/json",
        "api-key": api_key,
        "content-type": "application/json"
    }

    payload = {
        "sender": {
            "name": "Campus Find",
            "email": sender_email
        },
        "to": [
            {
                "email": owner_email
            }
        ],
        "subject": "Campus Find - Possible Item Match",
        "textContent": f"""
Hello!

A possible match has been confirmed by the admin.

Your Lost Item: {lost_item}
Found Item: {found_item}

Please contact your college administration
to verify and collect your item.

Thank you,
Campus Find Team
"""
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=15
        )

        if response.status_code in (200, 201, 202):
            return True, "Email sent successfully!"

        return False, f"Email error: {response.text}"

    except requests.RequestException as error:
        return False, str(error)
