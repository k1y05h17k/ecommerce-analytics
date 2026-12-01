import os

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

password_hash = os.environ.pop("JUPYTER_PASSWORD_HASH", "")
error = "Configure JUPYTER_PASSWORD_HASH com um hash Argon2id válido no arquivo .env."
if not password_hash.startswith("argon2:$argon2id$"):
    raise SystemExit(error)

try:
    PasswordHasher().verify(password_hash.removeprefix("argon2:"), "configuration-check")
except VerifyMismatchError:
    pass  # A mismatch confirms that the encoded hash was usable.
except (InvalidHashError, VerificationError):
    raise SystemExit(error) from None

config = get_config()  # noqa: F821 - injected by Jupyter's config loader
config.IdentityProvider.token = ""
config.PasswordIdentityProvider.hashed_password = password_hash
config.PasswordIdentityProvider.password_required = True
config.ServerApp.ip = "0.0.0.0"
config.ServerApp.port = 8888
config.ServerApp.port_retries = 0
config.ServerApp.open_browser = False
config.ServerApp.root_dir = "/notebooks"
