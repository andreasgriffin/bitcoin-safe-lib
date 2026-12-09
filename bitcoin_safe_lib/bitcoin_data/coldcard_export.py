import hashlib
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
        raise DecodingException("Coldcard export requires an extended public key")
    try:
        normalized = ConverterXpub.normalized_to_bip32(value)
        raw_key = base58.b58decode_check(normalized)
        if len(raw_key) != 78:
            raise ValueError("Invalid extended key length")
        key = ExtendedKey.from_bytes(raw_key)
        if key.is_private:
            raise ValueError("Private keys are not supported")
    except Exception as exc:
        raise DecodingException("Invalid Coldcard extended public key") from exc

    ConverterXpub.ensure_xpub_matches_network(normalized, network)
    try:
        bdk.Descriptor(f"wpkh({normalized}/0/*)", network_kind(network))
    except Exception as exc:
        raise DecodingException("Invalid Coldcard extended public key") from exc
    return normalized, key


def try_decode_coldcard_hardware_export(s: str, network: bdk.Network) -> SignerInfo | None:
    """Read the Coldcard hardware wallet JSON used by Electrum and BlueWallet."""
    text = s.strip()
    if text.startswith("'{") and text.endswith("}'"):
        text = text[1:-1]
    try:
        wallet = json.loads(text)
    except (ValueError, TypeError):
        return None
    if not isinstance(wallet, dict) or not isinstance(wallet.get("keystore"), dict):
        return None
    keystore = wallet["keystore"]
    if keystore.get("hw_type") != "coldcard":
        return None
    if wallet.get("wallet_type") != "standard" or keystore.get("type") != "hardware":
        raise DecodingException("Unsupported Coldcard wallet type")

    fingerprint_number = keystore.get("ckcc_xfp")
    if type(fingerprint_number) is not int or not 0 <= fingerprint_number <= 0xFFFFFFFF:
        raise DecodingException("Invalid Coldcard master fingerprint")
    fingerprint = fingerprint_number.to_bytes(4, "little").hex()

    path = keystore.get("derivation")
    if not isinstance(path, str) or not re.fullmatch(r"m(?:/[0-9]+[h']?)*", path):
        raise DecodingException("Invalid Coldcard derivation path")
    if any(int(part.rstrip("h'")) >= 0x80000000 for part in path.split("/")[1:]):
        raise DecodingException("Invalid Coldcard derivation path")
    try:
        components = parse_path(path)
    except ValueError as exc:
        raise DecodingException("Invalid Coldcard derivation path") from exc

    master_xpub, master = _public_key(keystore.get("ckcc_xpub"), network)
    xpub, account = _public_key(keystore.get("xpub"), network)
    digest = hashlib.new("ripemd160", hashlib.sha256(master.pubkey).digest()).digest()[:4].hex()
    if master.depth != 0 or master.parent_fingerprint != b"\0" * 4 or master.child_num != 0:
        raise DecodingException("Coldcard master key is not a root key")
    if digest != fingerprint:
        raise DecodingException("Coldcard master key fingerprint does not match")
    if account.depth != len(components) or (components and account.child_num != components[-1]):
        raise DecodingException("Coldcard account key does not match its derivation path")
    if not components and xpub != master_xpub:
        raise DecodingException("Coldcard root account key does not match its master key")
    if len(components) == 1 and account.parent_fingerprint.hex() != fingerprint:
        raise DecodingException("Coldcard account parent fingerprint does not match its master key")
    return SignerInfo(fingerprint=fingerprint, key_origin=path, xpub=xpub)
