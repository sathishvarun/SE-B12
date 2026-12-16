"""Turn on the 6-digit sign-in code for the admin page (two-step sign-in).

    python3 -m api.totp_setup

1. Run it. It prints a setup key.
2. On your phone, open Google Authenticator (or Microsoft Authenticator), tap +, "Enter a setup key",
   type the key, choose "Time based", save.
3. Paste the printed ADMIN_TOTP_SECRET=... line into .env and restart.
From then on the admin page asks for the 6-digit code from the app after your password.
"""
import urllib.parse

from .security import new_totp_secret, totp_now

if __name__ == "__main__":
    secret = new_totp_secret()
    pretty = " ".join(secret[i:i + 4] for i in range(0, len(secret), 4))
    uri = "otpauth://totp/AllyHive:admin?" + urllib.parse.urlencode({"secret": secret, "issuer": "AllyHive", "digits": 6, "period": 30})
    print("\nSetup key for your authenticator app (type it in, spaces don't matter):\n\n    " + pretty)
    print("\nOr open this link on your phone if your app supports it:\n    " + uri)
    print("\nCheck: the app should show this code right now: " + totp_now(secret))
    print("\nPaste this line into .env:\nADMIN_TOTP_SECRET=" + secret + "\n")
