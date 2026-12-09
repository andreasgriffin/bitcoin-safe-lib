import json
import re

import base58
import bdkpython as bdk
from hwilib.key import ExtendedKey

from bitcoin_safe_lib.bitcoin_data.signer_info import SignerInfo
from bitcoin_safe_lib.bitcoin_data.utils import DecodingException
from bitcoin_safe_lib.util import network_kind


def try_decode_coldcard_wasabi_export(s: str, network: bdk.Network) -> SignerInfo | None:
    """Decode Coldcard's Wasabi export using the caller's selected network.

    The export always uses xpub serialization and contains no network or path.
    Coldcard uses BIP84 account zero for the selected chain.
    """
    text = s.strip()
    if text.startswith("'{") and text.endswith("}'"):
        text = text[1:-1]
    try:
        wallet = json.loads(text)
    except (TypeError, ValueError):
        return None
    if not isinstance(wallet, dict) or "ColdCardFirmwareVersion" not in wallet:
        return None

    fingerprint = wallet.get("MasterFingerprint")
    if not isinstance(fingerprint, str) or not re.fullmatch(r"[0-9a-fA-F]{8}", fingerprint):
        raise DecodingException("Invalid Coldcard Wasabi master fingerprint")
    xpub = wallet.get("ExtPubKey")
    if not isinstance(xpub, str):
        raise DecodingException("Coldcard Wasabi export requires an extended public key")
    try:
        raw_key = base58.b58decode_check(xpub)
        if len(raw_key) != 78 or raw_key[:4] != ExtendedKey.MAINNET_PUBLIC:
            raise ValueError("Expected a serialized xpub")
        key = ExtendedKey.from_bytes(raw_key)
        if key.depth != 3 or key.child_num != 0x80000000:
            raise ValueError("Expected BIP84 account zero")
        # The export uses xpub even for test networks; only its version bytes change.
        if network != bdk.Network.BITCOIN:
            xpub = base58.b58encode_check(ExtendedKey.TESTNET_PUBLIC + raw_key[4:]).decode()
        bdk.Descriptor(f"wpkh({xpub}/0/*)", network_kind(network))
    except Exception as exc:
        raise DecodingException("Invalid Coldcard Wasabi account public key") from exc

    coin_type = 0 if network == bdk.Network.BITCOIN else 1
    return SignerInfo(fingerprint=fingerprint.lower(), key_origin=f"m/84h/{coin_type}h/0h", xpub=xpub)
