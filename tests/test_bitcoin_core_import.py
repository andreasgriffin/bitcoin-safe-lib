import json
from pathlib import Path

import bdkpython as bdk
import pytest

from bitcoin_safe_lib.bitcoin_data.data import Data, DataType
from bitcoin_safe_lib.bitcoin_data.signer_info import SignerInfo
from bitcoin_safe_lib.bitcoin_data.utils import DecodingException, InconsistentDescriptors, WrongNetwork


EXPORT = (Path(__file__).parent / "fixtures" / "coldcard_bitcoin_core.txt").read_text()


def test_coldcard_bitcoin_core_export():
    data = Data.from_str(EXPORT, network=bdk.Network.TESTNET4)
    assert data.data_type == DataType.Descriptor
    assert data.data.is_multipath()
    external, internal = data.data.to_single_descriptors()
    assert [str(external.derive_address(i, bdk.Network.TESTNET4)) for i in range(3)] == [
        "tb1qv45xankrnlvfd63l2vy3fcprwmguglu6jpeze2",
        "tb1qwrzyywwmy3c8hsmtvjj2xp4ee5nvhx5zd7zv6n",
        "tb1quhy94hpz2xhypn9jx2407k2s2uu33e2nl2y76n",
    ]
    assert "/1/*" in str(internal)
    signer = SignerInfo.decode_descriptor_as_signer_info(data.data_as_string(), bdk.Network.TESTNET4)
    assert signer.fingerprint == "38b19e38"
    assert signer.key_origin == "m/84h/1h/0h"
    assert (
        signer.xpub
        == "tpubDCmSB7pfghxGVmkDsTBB9pH16jPMz6bgea7NqjXjiB6TkgnkhkTHMF3gZRGqTmNaH38fbWsTZscvC2BZsDews2bxgxD6UVRDQDnrHcpZXqa"
    )
    assert signer.derivation_path == "/<0;1>/*"


def test_bitcoin_core_export_wrong_network():
    with pytest.raises(WrongNetwork):
        Data.from_str(EXPORT, network=bdk.Network.BITCOIN)


@pytest.mark.parametrize(
    "network", [bdk.Network.TESTNET, bdk.Network.TESTNET4, bdk.Network.SIGNET, bdk.Network.REGTEST]
)
def test_selected_test_network_is_used(network):
    assert Data.from_str(EXPORT, network=network).data.is_multipath()


def test_standalone_bitcoin_core_command():
    command = next(line for line in EXPORT.splitlines() if line.startswith("importdescriptors "))
    data = Data.from_str(command, network=bdk.Network.TESTNET4)
    assert data.data_type == DataType.Descriptor
    assert data.data.is_multipath()


def test_markdown_escaped_bitcoin_core_export():
    escaped = EXPORT.replace(" '", " \\'").replace("]'", "]\\'").replace("/*", r"/\*")
    assert Data.from_str(escaped, network=bdk.Network.TESTNET4).data.is_multipath()


def test_inconsistent_bitcoin_core_commands_are_rejected():
    changed = EXPORT.replace("/1/*)#3zqeqyt2", "/0/*)#qk9ca3mj", 1)
    with pytest.raises(InconsistentDescriptors):
        Data.from_str(changed, network=bdk.Network.TESTNET4)


def test_mismatched_importmulti_is_ignored():
    before, after = EXPORT.split("importmulti ", 1)
    after = after.replace("/1/*)#3zqeqyt2", "/0/*)#qk9ca3mj", 1)
    assert Data.from_str(before + "importmulti " + after, network=bdk.Network.TESTNET4).data.is_multipath()


def test_duplicate_importdescriptors_commands_are_rejected():
    command = next(line for line in EXPORT.splitlines() if line.startswith("importdescriptors "))
    with pytest.raises(DecodingException, match="exactly one"):
        Data.from_str(EXPORT + "\n" + command, network=bdk.Network.TESTNET4)


def test_reversed_descriptor_order():
    command = next(line for line in EXPORT.splitlines() if line.startswith("importdescriptors "))
    entries = json.loads(command[len("importdescriptors '") : -1])
    entries.reverse()
    data = Data.from_str(f"importdescriptors '{json.dumps(entries)}'", network=bdk.Network.TESTNET4)
    assert data.data.is_multipath()


def test_importmulti_only_is_not_recognized():
    command = next(line for line in EXPORT.splitlines() if line.startswith("importmulti "))
    with pytest.raises(DecodingException):
        Data.from_str(command, network=bdk.Network.TESTNET4)


def test_descriptor_key_network_is_checked_without_chain_header():
    command = next(line for line in EXPORT.splitlines() if line.startswith("importdescriptors "))
    with pytest.raises(WrongNetwork):
        Data.from_str(command, network=bdk.Network.BITCOIN)


def test_signer_extraction_requires_key_origin():
    descriptor = "wpkh(tpubDCmSB7pfghxGVmkDsTBB9pH16jPMz6bgea7NqjXjiB6TkgnkhkTHMF3gZRGqTmNaH38fbWsTZscvC2BZsDews2bxgxD6UVRDQDnrHcpZXqa/0/*)"
    with pytest.raises(ValueError, match="origin and fingerprint"):
        SignerInfo.decode_descriptor_as_signer_info(descriptor, bdk.Network.TESTNET4)


@pytest.mark.parametrize(
    "broken",
    [
        EXPORT.replace("#qk9ca3mj", "#qk9ca3ma", 1),
        EXPORT.replace('"internal": true', '"internal": false', 1),
        EXPORT.replace('"active": true', '"active": nope', 1),
    ],
)
def test_invalid_bitcoin_core_export_is_rejected(broken):
    with pytest.raises(DecodingException):
        Data.from_str(broken, network=bdk.Network.TESTNET4)
