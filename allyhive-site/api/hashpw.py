"""Make the admin password hash for .env (the password itself is never stored).

    python3 -m api.hashpw
"""
import getpass
import hashlib
import os
import sys


def make(password: str, iters: int = 310_000) -> str:
    salt = os.urandom(16)
    return "pbkdf2_sha256$%d$%s$%s" % (iters, salt.hex(), hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iters).hex())


if __name__ == "__main__":
    pw = sys.argv[1] if len(sys.argv) > 1 else getpass.getpass("New admin password (12+ characters): ")
    if len(pw) < 12:
        sys.exit("Use at least 12 characters.")
    print("\nPaste this line into .env:\nADMIN_PASSWORD_HASH=" + make(pw))
