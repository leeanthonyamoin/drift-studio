"""Make a secret for two-step owner login. Nothing is saved.

    python -m scripts.totp_secret

Add the key to an authenticator app, then set it as OWNER_TOTP_SECRET and restart the backend.
To switch two-step login off again, or if the phone is lost, empty OWNER_TOTP_SECRET.
"""

import pyotp


def main() -> None:
    secret = pyotp.random_base32()
    print(f"Key for the authenticator app and OWNER_TOTP_SECRET: {secret}")
    print(f"Or as a link: {pyotp.TOTP(secret).provisioning_uri('owner', issuer_name='Drift Studio')}")


if __name__ == "__main__":
    main()
