import json
import re
from typing import Any

import base58
import bdkpython as bdk
from hwilib.key import ExtendedKey, parse_path

from bitcoin_safe_lib.bitcoin_data.converter_xpub import ConverterXpub
from bitcoin_safe_lib.bitcoin_data.signer_info import SignerInfo
from bitcoin_safe_lib.bitcoin_data.utils import DecodingException
from bitcoin_safe_lib.util import network_kind


def _public_key(value: Any, network: bdk.Network) -> tuple[str, ExtendedKey]:
    if not isinstance(value, str):
        raise DecodingException("Keystore requires an extended public key")
    try:
        normalized = ConverterXpub.normalized_to_bip32(value)
        raw_key = base58.b58decode_check(normalized)
        if len(raw_key) != 78:
            raise ValueError("Invalid extended key length")
        key = ExtendedKey.from_bytes(raw_key)
        if key.is_private:
            raise ValueError("Private keys are not supported")
    except Exception as exc:
        raise DecodingException("Invalid keystore extended public key") from exc

    ConverterXpub.ensure_xpub_matches_network(normalized, network)
    try:
        bdk.Descriptor(f"wpkh({normalized}/0/*)", network_kind(network))
    except Exception as exc:
        raise DecodingException("Invalid keystore extended public key") from exc
    return normalized, key


def try_decode_keystore_signer_info(s: str, network: bdk.Network) -> SignerInfo | None:
    """Read signer information from an Electrum-style keystore."""
    text = s.strip()
    if text.startswith("'{") and text.endswith("}'"):
        text = text[1:-1]
    try:
        wallet = json.loads(text)
    except (ValueError, TypeError):
        return None
    if not isinstance(wallet, dict):
        return None
    keystore = wallet.get("keystore", wallet)
    if not isinstance(keystore, dict) or not {"derivation", "xpub"} <= keystore.keys():
        return None
    root_fingerprint = keystore.get("root_fingerprint")
    fingerprint_number = keystore.get("ckcc_xfp")
    if root_fingerprint is None and fingerprint_number is None:
        return None
    if root_fingerprint is not None and (
        not isinstance(root_fingerprint, str) or not re.fullmatch(r"[0-9a-fA-F]{8}", root_fingerprint)
    ):
        raise DecodingException("Invalid keystore master fingerprint")
    fingerprint = root_fingerprint.lower() if root_fingerprint is not None else None
    if fingerprint_number is not None:
        if type(fingerprint_number) is not int or not 0 <= fingerprint_number <= 0xFFFFFFFF:
            raise DecodingException("Invalid keystore master fingerprint")
        coldcard_fingerprint = fingerprint_number.to_bytes(4, "little").hex()
        if fingerprint is not None and fingerprint != coldcard_fingerprint:
            raise DecodingException("Conflicting keystore master fingerprints")
        fingerprint = coldcard_fingerprint
    assert fingerprint is not None

    path = keystore.get("derivation")
    if not isinstance(path, str) or not re.fullmatch(r"m(?:/[0-9]+[h']?)*", path):
        raise DecodingException("Invalid keystore derivation path")
    if any(int(part.rstrip("h'")) >= 0x80000000 for part in path.split("/")[1:]):
        raise DecodingException("Invalid keystore derivation path")
    try:
        components = parse_path(path)
    except ValueError as exc:
        raise DecodingException("Invalid keystore derivation path") from exc

    xpub, account = _public_key(keystore.get("xpub"), network)
    if account.depth != len(components) or (components and account.child_num != components[-1]):
        raise DecodingException("Keystore account key does not match its derivation path")
    return SignerInfo(fingerprint=fingerprint, key_origin=path, xpub=xpub)
