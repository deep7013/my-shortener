import secrets

from passlib.hash import argon2


def generate_otp():
    return str(secrets.randbelow(900000) + 100000)  # 6-digit


def hash_otp(otp):
    return argon2.hash(otp)


def verify_otp(otp, otp_hash):
    return argon2.verify(otp, otp_hash)
