import json
from copy import deepcopy
from typing import Any

import base58
import bdkpython as bdk
import pytest

from bitcoin_safe_lib.bitcoin_data.data import Data, DataType
from bitcoin_safe_lib.bitcoin_data.signer_info import SignerInfo
from bitcoin_safe_lib.bitcoin_data.utils import DecodingException, WrongNetwork


# The supplied Electrum and BlueWallet examples have identical JSON payloads.
ELECTRUM_AND_BLUEWALLET_JSON = '{"seed_version": 17, "use_encryption": false, "wallet_type": "standard", "keystore": {"type": "hardware", "hw_type": "coldcard", "label": "Coldcard Import 38B19E38", "ckcc_xfp": 949924152, "ckcc_xpub": "tpubD6NzVbkrYhZ4Y6ihVfBro286abBgrVUco9ukgakmUDjGzntK1kvpEkrFfUsmkqTskG7Dbhbk1EseNhJ57ZeXppPzrGUp6raLGdQGYbBPzRf", "derivation": "m/84h/1h/0h", "xpub": "vpub5YjH3Yf9g4urXPB8kYcqXikdRfzp7U7dGiUdvPgpcFaouCVb8DH4xg4aGyGswT7VfrN9UzAU7T5mjGTq2xygP7nTtg4wd981Gp59kP4adWz"}}'
EXPORT: dict[str, Any] = json.loads(ELECTRUM_AND_BLUEWALLET_JSON)


@pytest.mark.parametrize("quoted", [False, True])
@pytest.mark.parametrize(
    "source",
    [
        pytest.param(ELECTRUM_AND_BLUEWALLET_JSON, id="electrum"),
        pytest.param(ELECTRUM_AND_BLUEWALLET_JSON, id="bluewallet"),
    ],
)
def test_coldcard_electrum_and_bluewallet_export(source, quoted):
    if quoted:
        source = f"'{source}'"
    data = Data.from_str(source, network=bdk.Network.TESTNET4)
    assert data.data_type == DataType.SignerInfo
    assert data.data.fingerprint == "38b19e38"
    assert data.data.key_origin == "m/84h/1h/0h"
    assert (
        data.data.xpub
        == "tpubDCmSB7pfghxGVmkDsTBB9pH16jPMz6bgea7NqjXjiB6TkgnkhkTHMF3gZRGqTmNaH38fbWsTZscvC2BZsDews2bxgxD6UVRDQDnrHcpZXqa"
    )
    assert data.data.derivation_path is None
    descriptor = bdk.Descriptor(
        f"wpkh([{data.data.fingerprint}/84h/1h/0h]{data.data.xpub}/0/*)", bdk.NetworkKind.TEST
    )
    assert (
        str(descriptor.derive_address(0, bdk.Network.TESTNET4))
        == "tb1qv45xankrnlvfd63l2vy3fcprwmguglu6jpeze2"
    )


def test_coldcard_bluewallet_wrong_network():
    with pytest.raises(WrongNetwork):
        Data.from_str(json.dumps(EXPORT), network=bdk.Network.BITCOIN)


@pytest.mark.parametrize("metadata", ["missing", "different", "invalid"])
def test_keystore_detection_ignores_optional_device_metadata(metadata):
    wallet = deepcopy(EXPORT)
    keystore = wallet["keystore"]
    for field in ("hw_type", "type", "ckcc_xpub", "label"):
        if metadata == "missing":
            del keystore[field]
        else:
            keystore[field] = "another-device" if metadata == "different" else {"invalid": True}
    wallet["wallet_type"] = {"unrelated": True}
    data = Data.from_str(json.dumps(wallet), bdk.Network.TESTNET4)
    assert data.data_type == DataType.SignerInfo
    assert data.data.fingerprint == "38b19e38"
    assert data.data.key_origin == "m/84h/1h/0h"


@pytest.mark.parametrize("nested", [True, False])
def test_electrum_keystore_with_root_fingerprint(nested):
    keystore = {
        "root_fingerprint": "38B19E38",
        "derivation": "m/84h/1h/0h",
        "xpub": EXPORT["keystore"]["xpub"],
        "hw_type": "trezor",
    }
    data = Data.from_str(json.dumps({"keystore": keystore} if nested else keystore), bdk.Network.TESTNET4)
    assert data.data_type == DataType.SignerInfo
    assert data.data.fingerprint == "38b19e38"
    assert data.data.key_origin == "m/84h/1h/0h"


def test_conflicting_keystore_fingerprints_are_rejected():
    wallet = deepcopy(EXPORT)
    wallet["keystore"]["root_fingerprint"] = "deadbeef"
    with pytest.raises(DecodingException, match="fingerprint"):
        Data.from_str(json.dumps(wallet), bdk.Network.TESTNET4)


def test_matching_keystore_fingerprint_formats_are_accepted():
    wallet = deepcopy(EXPORT)
    wallet["keystore"]["root_fingerprint"] = "38B19E38"
    assert Data.from_str(json.dumps(wallet), bdk.Network.TESTNET4).data.fingerprint == "38b19e38"


@pytest.mark.parametrize("field", ["ckcc_xfp", "derivation", "xpub"])
def test_keystore_without_required_signer_information_is_not_recognized(field):
    wallet = deepcopy(EXPORT)
    del wallet["keystore"][field]
    with pytest.raises(DecodingException):
        Data.from_str(json.dumps(wallet), bdk.Network.TESTNET4)


@pytest.mark.parametrize("fingerprint", ["nothex01", "1234", 12345678])
def test_invalid_root_fingerprint_is_rejected(fingerprint):
    wallet = deepcopy(EXPORT)
    del wallet["keystore"]["ckcc_xfp"]
    wallet["keystore"]["root_fingerprint"] = fingerprint
    with pytest.raises(DecodingException, match="fingerprint"):
        Data.from_str(json.dumps(wallet), bdk.Network.TESTNET4)


def test_signer_descriptor_requires_origin():
    normalized = Data.from_str(json.dumps(EXPORT), bdk.Network.TESTNET4).data.xpub
    with pytest.raises(ValueError, match="origin and fingerprint"):
        SignerInfo.decode_descriptor_as_signer_info(f"wpkh({normalized}/0/*)", bdk.Network.TESTNET4)


@pytest.mark.parametrize(
    "network", [bdk.Network.TESTNET, bdk.Network.TESTNET4, bdk.Network.SIGNET, bdk.Network.REGTEST]
)
def test_coldcard_bluewallet_test_networks(network):
    assert Data.from_str(json.dumps(EXPORT), network=network).data.fingerprint == "38b19e38"


def test_coldcard_bluewallet_mainnet():
    wallet = deepcopy(EXPORT)
    for key_name, version in [("ckcc_xpub", "0488b21e"), ("xpub", "04b24746")]:
        payload = base58.b58decode_check(wallet["keystore"][key_name])
        wallet["keystore"][key_name] = base58.b58encode_check(bytes.fromhex(version) + payload[4:]).decode()
    data = Data.from_str(json.dumps(wallet), bdk.Network.BITCOIN)
    assert data.data.xpub.startswith("xpub")
    assert data.data.fingerprint == "38b19e38"
    with pytest.raises(WrongNetwork):
        Data.from_str(json.dumps(wallet), bdk.Network.TESTNET4)


@pytest.mark.parametrize(
    ("field", "value", "error"),
    [
        ("ckcc_xfp", True, "Invalid keystore master fingerprint"),
        ("ckcc_xfp", -1, "Invalid keystore master fingerprint"),
        ("ckcc_xfp", 0x100000000, "Invalid keystore master fingerprint"),
        ("xpub", EXPORT["keystore"]["xpub"][:-1] + "A", "Invalid keystore extended public key"),
        ("derivation", "m/84h/1h/1h", "account key does not match"),
        ("derivation", "m/84h/1h", "account key does not match"),
        ("derivation", "m/2147483648h/1h/0h", "Invalid keystore derivation path"),
        ("derivation", "m/84h/1h/*", "Invalid keystore derivation path"),
    ],
)
def test_coldcard_bluewallet_rejects_invalid_metadata(field, value, error):
    wallet = deepcopy(EXPORT)
    wallet["keystore"][field] = value
    with pytest.raises(DecodingException, match=error):
        Data.from_str(json.dumps(wallet), bdk.Network.TESTNET4)
