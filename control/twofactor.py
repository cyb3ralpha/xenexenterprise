"""Time-based one-time passwords (RFC 6238) for two-factor login.

Works with any authenticator app (Google Authenticator, Microsoft Authenticator,
1Password, Authy...). Uses only the Python standard library.
"""
import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

STEP = 30      # seconds per code
DIGITS = 6
WINDOW = 1     # accept the previous/next code too, for clock drift
ISSUER = "Xenex Dashboard"


def new_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _code(secret, step):
    key = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
    digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(value % 10 ** DIGITS).zfill(DIGITS)


def current_step(now=None):
    return int((now if now is not None else time.time()) // STEP)


def verify(secret, code, last_used_step=0, now=None):
    """Return the matching time step if `code` is valid and not reused, else None."""
    code = "".join(ch for ch in str(code or "") if ch.isdigit())
    if len(code) != DIGITS:
        return None
    step = current_step(now)
    for s in range(step - WINDOW, step + WINDOW + 1):
        if s > last_used_step and hmac.compare_digest(_code(secret, s), code):
            return s
    return None


def provisioning_uri(secret, account):
    label = quote(f"{ISSUER}:{account}")
    return f"otpauth://totp/{label}?secret={secret}&issuer={quote(ISSUER)}&digits={DIGITS}&period={STEP}"


def qr_svg(uri):
    """QR code as an inline SVG string (empty if the QR library isn't installed)."""
    try:
        import segno
    except ImportError:
        return ""
    return segno.make(uri, error="m").svg_inline(scale=5, border=2, dark="#0B1220", light="#ffffff")


# ---------------------------------------------------------------- recovery codes

def _hash(code):
    return hashlib.sha256(code.replace("-", "").strip().lower().encode()).hexdigest()


def new_recovery_codes(n=8):
    """Return (plain codes to show once, newline-joined hashes to store)."""
    codes = [f"{secrets.token_hex(3)}-{secrets.token_hex(3)}" for _ in range(n)]
    return codes, "\n".join(_hash(c) for c in codes)


def use_recovery_code(stored, code):
    """Return the remaining hashes if `code` matches one (and remove it), else None."""
    hashes = [h for h in (stored or "").splitlines() if h]
    h = _hash(code or "")
    for i, candidate in enumerate(hashes):
        if hmac.compare_digest(candidate, h):
            return "\n".join(hashes[:i] + hashes[i + 1:])
    return None
