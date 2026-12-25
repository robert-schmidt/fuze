"""The Lighter API key, one per network. Typed by the user at a terminal (`fuze keys`), never anywhere else.

Kept in the OS keyring when the optional `keyring` package has a working backend, otherwise in a file readable by the
owner only (0600) in the FUZE folder. Set FUZE_NO_KEYRING=1 to use the file (a server without a desktop keyring).
Never printed, logged, written to status.json, returned by the MCP server or taken as a command-line argument.
The MCP server never imports this module's `load`: it only sees "set" or "missing".
"""

from __future__ import annotations

import os
import re

from fuze import config

SERVICE = "fuze-agent"
# A Lighter API private key in hexadecimal characters (0x in front is allowed): 64 for the ECDSA keys Lighter makes since
# December 2026, 80 for the older Schnorr keys, which it retires on 15 January 2027. A wallet's private key has 64 too,
# so a new 64-character key is stored only once Lighter confirms it (cli._keys_prompt, lighter_venue.confirm).
KEY_HEX, OLD_HEX = 64, 80
SHAPE = re.compile(r"(?:0x)?(?:[0-9a-fA-F]{%d}|[0-9a-fA-F]{%d})" % (KEY_HEX, OLD_HEX))
OLD_NOTE = ("This is one of Lighter's older API keys (80 hexadecimal characters). Lighter retires them on 15 January "
            "2027: register a new key on Lighter before then and enter it with `fuze keys {net}`.")


def _keyring():
    """The keyring module when it has a real backend, else None."""
    if os.environ.get("FUZE_NO_KEYRING"):
        return None
    try:
        import keyring
        from keyring.backends import fail
        return None if isinstance(keyring.get_keyring(), fail.Keyring) else keyring
    except Exception:  # not installed, or no usable backend
        return None


def _file(net: str):
    return config.home() / f"lighter-{net}.key"


def _where() -> dict:
    return config.read_json(config.home() / "keys.json", {}) or {}


def clean(text: str) -> str:
    """The key without spaces or 0x, or ValueError (whose text never contains the key)."""
    text = (text or "").strip()
    if not SHAPE.fullmatch(text):
        digits = len(text.removeprefix("0x")) if re.fullmatch(r"(?:0x)?[0-9a-fA-F]+", text) else None
        what = f"it has {digits} hexadecimal characters" if digits is not None else "it is not hexadecimal text"
        raise ValueError(f"that is not a Lighter API private key: those are {KEY_HEX} hexadecimal characters, "
                         f"or {OLD_HEX} for an older key (0x in front is allowed), and {what}. Nothing was saved.")
    return text.removeprefix("0x")


def old(secret: str) -> bool:
    """Whether a cleaned key is of the older kind that Lighter retires on 15 January 2027."""
    return len(secret) == OLD_HEX


def save(net: str, secret: str) -> str:
    """Store the key for `net`; returns where ("the OS keyring" or the file path)."""
    secret = clean(secret)
    home = config.ensure_home()
    where = "file"
    kr = _keyring()
    if kr:
        try:
            kr.set_password(SERVICE, f"lighter-{net}", secret)
            where = "keyring"
            _file(net).unlink(missing_ok=True)
        except Exception:
            where = "file"
    if where == "file":
        config.atomic_write(_file(net), secret)
    config.write_json(home / "keys.json", {**_where(), net: where})
    return "the OS keyring" if where == "keyring" else str(_file(net))


def load(net: str) -> str | None:
    """The key, for the agent's own use only. Never pass it to anything that prints, logs or returns it."""
    if _where().get(net) == "keyring":
        kr = _keyring()
        try:
            return kr.get_password(SERVICE, f"lighter-{net}") if kr else None
        except Exception:
            return None
    try:
        return _file(net).read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def state(net: str) -> str:
    """ "set" or "missing", without reading the key itself."""
    where = _where().get(net)
    if where == "keyring":
        return "set"
    return "set" if where == "file" and _file(net).is_file() else "missing"


def delete(net: str) -> None:
    kr = _keyring()
    if kr and _where().get(net) == "keyring":
        try:
            kr.delete_password(SERVICE, f"lighter-{net}")
        except Exception:
            pass
    _file(net).unlink(missing_ok=True)
    w = _where()
    w.pop(net, None)
    config.write_json(config.ensure_home() / "keys.json", w)
