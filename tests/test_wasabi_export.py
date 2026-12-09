import json
from copy import deepcopy
from typing import Any

import base58
import bdkpython as bdk
import pytest

from bitcoin_safe_lib.bitcoin_data.data import Data, DataType
from bitcoin_safe_lib.bitcoin_data.utils import DecodingException


EXPORT: dict[str, Any] = {
    "ColdCardFirmwareVersion": "1.5.0Q",
    "MasterFingerprint": "38B19E38",
    "ExtPubKey": "xpub6CPoeszyyRzpDyZNRGC5wtwdmcHhzi6d6wX5VBUbNGLa1Q83dXcCCoNrKPC3wGRLV8bkywMb2mnsVqgxUMohyb9fdMTnnxkypGCSXcbi72X",
}
TPUB = "tpubDCmSB7pfghxGVmkDsTBB9pH16jPMz6bgea7NqjXjiB6TkgnkhkTHMF3gZRGqTmNaH38fbWsTZscvC2BZsDews2bxgxD6UVRDQDnrHcpZXqa"


@pytest.mark.parametrize("quoted", [False, True])
def test_wasabi_export_mainnet(quoted):
    text = json.dumps(EXPORT)
    if quoted:
        text = f"'{text}'"
    data = Data.from_str(text, bdk.Network.BITCOIN)
    assert data.data_type == DataType.SignerInfo
    assert data.data.fingerprint.lower() == "38b19e38"
    assert data.data.key_origin == "m/84h/0h/0h"
    assert data.data.xpub == EXPORT["ExtPubKey"]


@pytest.mark.parametrize(
    "network", [bdk.Network.TESTNET, bdk.Network.TESTNET4, bdk.Network.SIGNET, bdk.Network.REGTEST]
)
def test_wasabi_export_test_network(network):
    data = Data.from_str(json.dumps(EXPORT), network, data_type=DataType.SignerInfo)
    assert data.data_type == DataType.SignerInfo
    assert data.data.fingerprint.lower() == "38b19e38"
    assert data.data.key_origin == "m/84h/1h/0h"
    assert data.data.xpub == TPUB
    if network in (bdk.Network.TESTNET, bdk.Network.TESTNET4):
        desc = bdk.Descriptor(f"wpkh([38b19e38/84h/1h/0h]{TPUB}/0/*)", bdk.NetworkKind.TEST)
        assert str(desc.derive_address(0, network)) == "tb1qv45xankrnlvfd63l2vy3fcprwmguglu6jpeze2"


def test_wasabi_rejects_corrupted_fingerprint_and_key():
    for field, value in [("MasterFingerprint", "nothex01"), ("ExtPubKey", EXPORT["ExtPubKey"][:-1] + "A")]:
        wallet = deepcopy(EXPORT)
        wallet[field] = value
        with pytest.raises(DecodingException):
            Data.from_str(json.dumps(wallet), bdk.Network.BITCOIN)


def test_wasabi_rejects_wrong_account_child():
    wallet = deepcopy(EXPORT)
    payload = bytearray(base58.b58decode_check(wallet["ExtPubKey"]))
    payload[9:13] = (0x80000001).to_bytes(4, "big")
    wallet["ExtPubKey"] = base58.b58encode_check(bytes(payload)).decode()
    with pytest.raises(DecodingException):
        Data.from_str(json.dumps(wallet), bdk.Network.BITCOIN)


@pytest.mark.parametrize("mutation", ["depth", "public_key", "testnet_version"])
def test_wasabi_rejects_invalid_serialized_account_key(mutation):
    wallet = deepcopy(EXPORT)
    payload = bytearray(base58.b58decode_check(wallet["ExtPubKey"]))
    if mutation == "depth":
        payload[4] = 2
    elif mutation == "public_key":
        payload[45:78] = b"\x02" + b"\xff" * 32
    else:
        payload[:4] = bytes.fromhex("043587cf")
    wallet["ExtPubKey"] = base58.b58encode_check(bytes(payload)).decode()
    with pytest.raises(DecodingException, match="account public key"):
        Data.from_str(json.dumps(wallet), bdk.Network.TESTNET4)


@pytest.mark.parametrize("field", ["MasterFingerprint", "ExtPubKey"])
def test_wasabi_requires_fingerprint_and_key(field):
    wallet = deepcopy(EXPORT)
    del wallet[field]
    with pytest.raises(DecodingException):
        Data.from_str(json.dumps(wallet), bdk.Network.BITCOIN)
