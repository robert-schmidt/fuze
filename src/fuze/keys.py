"""The exchange's API key, one per exchange and network. Typed by the user at a terminal (`fuze keys`), never anywhere
else. On Lighter it is an API key registered on the account; on Hyperliquid the private key of an API wallet the account
approved, which can trade for it and cannot withdraw.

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
WALLET_KEY = re.compile(r"(?:0x)?[0-9a-fA-F]{64}")  # Hyperliquid: an API wallet's private key, as any wallet's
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


def file(net: str, exchange: str = "lighter"):
    """The key file used without a keyring."""
    return config.home() / f"{exchange}-{net}.key"


def _slot(net: str, exchange: str) -> str:
    """This key's entry in keys.json: the network alone for Lighter, as every version before 0.27.0 wrote it."""
    return net if exchange == "lighter" else f"{exchange}-{net}"


def _where() -> dict:
    return config.read_json(config.home() / "keys.json", {}) or {}


def clean(text: str, exchange: str = "lighter") -> str:
    """The key without spaces or 0x, or ValueError (whose text never contains the key)."""
    text = (text or "").strip()
    if not (WALLET_KEY if exchange == "hyperliquid" else SHAPE).fullmatch(text):
        digits = len(text.removeprefix("0x")) if re.fullmatch(r"(?:0x)?[0-9a-fA-F]+", text) else None
        what = f"it has {digits} hexadecimal characters" if digits is not None else "it is not hexadecimal text"
        if exchange == "hyperliquid":
            raise ValueError("that is not an API wallet's private key: those are 64 hexadecimal characters (0x in front "
                             f"is allowed), and {what}. Nothing was saved.")
        raise ValueError(f"that is not a Lighter API private key: those are {KEY_HEX} hexadecimal characters, "
                         f"or {OLD_HEX} for an older key (0x in front is allowed), and {what}. Nothing was saved.")
    return text.removeprefix("0x")


def old(secret: str) -> bool:
    """Whether a cleaned key is of the older kind that Lighter retires on 15 January 2027."""
    return len(secret) == OLD_HEX


def save(net: str, secret: str, exchange: str = "lighter") -> str:
    """Store the key for `net`; returns where ("the OS keyring" or the file path)."""
    secret = clean(secret, exchange)
    home = config.ensure_home()
    where = "file"
    kr = _keyring()
    if kr:
        try:
            kr.set_password(SERVICE, f"{exchange}-{net}", secret)
            where = "keyring"
            file(net, exchange).unlink(missing_ok=True)
        except Exception:
            where = "file"
    if where == "file":
        config.atomic_write(file(net, exchange), secret)
    config.write_json(home / "keys.json", {**_where(), _slot(net, exchange): where})
    return "the OS keyring" if where == "keyring" else str(file(net, exchange))


def load(net: str, exchange: str = "lighter") -> str | None:
    """The key, for the agent's own use only. Never pass it to anything that prints, logs or returns it."""
    if _where().get(_slot(net, exchange)) == "keyring":
        kr = _keyring()
        try:
            return kr.get_password(SERVICE, f"{exchange}-{net}") if kr else None
        except Exception:
            return None
    try:
        return file(net, exchange).read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def state(net: str, exchange: str = "lighter") -> str:
    """ "set" or "missing", without reading the key itself."""
    where = _where().get(_slot(net, exchange))
    if where == "keyring":
        return "set"
    return "set" if where == "file" and file(net, exchange).is_file() else "missing"


def delete(net: str, exchange: str = "lighter") -> None:
    kr = _keyring()
    if kr and _where().get(_slot(net, exchange)) == "keyring":
        try:
            kr.delete_password(SERVICE, f"{exchange}-{net}")
        except Exception:
            pass
    file(net, exchange).unlink(missing_ok=True)
    w = _where()
    w.pop(_slot(net, exchange), None)
    config.write_json(config.ensure_home() / "keys.json", w)
