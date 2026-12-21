import os

import requests


def send_email(to_email: str, subject: str, body: str) -> bool:
    try:
        response = requests.post(
            "https://api.brevo.com/v3/smtp/email",
            headers={"api-key": os.environ["BREVO_API_KEY"]},
            json={
                "sender": {
                    "email": os.environ["BREVO_SENDER_EMAIL"],
                    "name": "My Shortener",
                },
                "to": [{"email": to_email}],
                "subject": subject,
                "textContent": body,
            },
            timeout=8,
            allow_redirects=False,
        )
        return response.status_code == 201
    except (KeyError, requests.RequestException):
        return False
