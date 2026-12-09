import bdkpython as bdk
import pytest

from bitcoin_safe_lib.bitcoin_data.data import Data, DataType
from bitcoin_safe_lib.bitcoin_data.utils import WrongNetwork
from bitcoin_safe_lib.bitcoin_data.signer_info import SignerInfo


def test_testnet4_signer_descriptor_network():
    descriptor = "wpkh([38b19e38/84h/1h/0h]tpubDCmSB7pfghxGVmkDsTBB9pH16jPMz6bgea7NqjXjiB6TkgnkhkTHMF3gZRGqTmNaH38fbWsTZscvC2BZsDews2bxgxD6UVRDQDnrHcpZXqa/0/*)"
    signer = SignerInfo.decode_descriptor_as_signer_info(descriptor, bdk.Network.TESTNET4)
    assert signer.fingerprint == "38b19e38"
    assert signer.key_origin == "m/84h/1h/0h"
    with pytest.raises(WrongNetwork):
        SignerInfo.decode_descriptor_as_signer_info(descriptor, bdk.Network.BITCOIN)


def test_signer_descriptor_requires_origin():
    descriptor = "wpkh(tpubDCmSB7pfghxGVmkDsTBB9pH16jPMz6bgea7NqjXjiB6TkgnkhkTHMF3gZRGqTmNaH38fbWsTZscvC2BZsDews2bxgxD6UVRDQDnrHcpZXqa/0/*)"
    with pytest.raises(ValueError, match="origin and fingerprint"):
        SignerInfo.decode_descriptor_as_signer_info(descriptor, bdk.Network.TESTNET4)


def test_SignerInfo():
    # test SignerInfo
    s = "[a42c6dd3/84'/1'/0']tpubDDnGNapGEY6AZAdQbfRJgMg9fvz8pUBrLwvyvUqEgcUfgzM6zc2eVK4vY9x9L5FJWdX8WumXuLEDV5zDZnTfbn87vLe9XceCFwTu9so9Kks"
    data = Data.from_str(s, network=bdk.Network.REGTEST)
    assert data.data_type == DataType.SignerInfo
    assert data.data == SignerInfo(
        **{
            "xpub": "tpubDDnGNapGEY6AZAdQbfRJgMg9fvz8pUBrLwvyvUqEgcUfgzM6zc2eVK4vY9x9L5FJWdX8WumXuLEDV5zDZnTfbn87vLe9XceCFwTu9so9Kks",
            "fingerprint": "a42c6dd3",
            "key_origin": "m/84h/1h/0h",
        }
    )

    # test SignerInfo with h instead of '
    s = "[a42c6dd3/84h/1h/0h]tpubDDnGNapGEY6AZAdQbfRJgMg9fvz8pUBrLwvyvUqEgcUfgzM6zc2eVK4vY9x9L5FJWdX8WumXuLEDV5zDZnTfbn87vLe9XceCFwTu9so9Kks"
    data = Data.from_str(s, network=bdk.Network.REGTEST)
    assert data.data_type == DataType.SignerInfo
    assert data.data == SignerInfo(
        **{
            "xpub": "tpubDDnGNapGEY6AZAdQbfRJgMg9fvz8pUBrLwvyvUqEgcUfgzM6zc2eVK4vY9x9L5FJWdX8WumXuLEDV5zDZnTfbn87vLe9XceCFwTu9so9Kks",
            "fingerprint": "a42c6dd3",
            "key_origin": "m/84h/1h/0h",
        }
    )

    # test SignerInfo with derivation_path
    s = "[a42c6dd3/84'/1'/0']tpubDDnGNapGEY6AZAdQbfRJgMg9fvz8pUBrLwvyvUqEgcUfgzM6zc2eVK4vY9x9L5FJWdX8WumXuLEDV5zDZnTfbn87vLe9XceCFwTu9so9Kks/0/*"
    data = Data.from_str(s, network=bdk.Network.REGTEST)
    assert data.data_type == DataType.SignerInfo
    assert data.data == SignerInfo(
        **{
            "xpub": "tpubDDnGNapGEY6AZAdQbfRJgMg9fvz8pUBrLwvyvUqEgcUfgzM6zc2eVK4vY9x9L5FJWdX8WumXuLEDV5zDZnTfbn87vLe9XceCFwTu9so9Kks",
            "fingerprint": "a42c6dd3",
            "key_origin": "m/84h/1h/0h",
            "derivation_path": "/0/*",
        }
    )

    # test slip132
    s = "[7cf42c8e/84h/1h/0h]vpub5ZfBcsqfiq4GvTyyYpJW13W9KyZTT1TXNd4bvVk8TZ5ShYh2Bjfm5PyVhcSoLwAr23iRUvYtpza8wmCKPYu8ECKyZPAfwDaFniMjpzACeqJ"
    data = Data.from_str(s, network=bdk.Network.REGTEST)
    assert data.data_type == DataType.SignerInfo
    assert data.data == SignerInfo(
        **{
            "xpub": "tpubDDhLkT1BjU6gtrZ4firqd92X12x1KdwakUhLqqb3ZUb6Z2zBmGqyTxxbz4SksFRvdEUwbTFtHR7HQWv4DoaPi79UMfJpnZsTv85SNCfeePi",
            "fingerprint": "7cf42c8e",
            "key_origin": "m/84h/1h/0h",
        }
    )

    # test slip132 multisig (the xpub is at a different derivation path)
    s = "[7cf42c8e/48h/1h/0h/2h]Vpub5kwQ4Q4rGphWbu7SwK9TkPwgPkTKykZZLL22mavN7y9uH7gmQB8doAfx6sJrCtfam33p4vYUrZRdzYp8Ky5ogHB6ioUFA6XFCzM2wkeko6v"
    data = Data.from_str(s, network=bdk.Network.REGTEST)
    assert data.data_type == DataType.SignerInfo
    assert data.data.__dict__ == {
        "xpub": "tpubDE5U4jVviWBZ9iXA7ZEpYR8FM1oce2N2Pv16mfVjr7q9WRR2DJva6co8acMLAmhm8kkMJsFMRmaHL8v6rzc81hsvgcVzc3MTSfnrtwYZMMy",
        "fingerprint": "7cf42c8e",
        "key_origin": "m/48h/1h/0h/2h",
        "derivation_path": None,
        "first_address": None,
        "name": None,
    }

    assert data.data == SignerInfo(
        **{
            "xpub": "tpubDE5U4jVviWBZ9iXA7ZEpYR8FM1oce2N2Pv16mfVjr7q9WRR2DJva6co8acMLAmhm8kkMJsFMRmaHL8v6rzc81hsvgcVzc3MTSfnrtwYZMMy",
            "fingerprint": "7cf42c8e",
            "key_origin": "m/48'/1'/0'/2'",
        }
    )

    # cobo
    s = """{"xfp":"7cf42c8e","xpub":"tpubDE5U4jVviWBZ9iXA7ZEpYR8FM1oce2N2Pv16mfVjr7q9WRR2DJva6co8acMLAmhm8kkMJsFMRmaHL8v6rzc81hsvgcVzc3MTSfnrtwYZMMy","path":"m/48'/0'/0'/2'"}"""
    data = Data.from_str(s, network=bdk.Network.REGTEST)
    assert data.data_type == DataType.SignerInfo
    assert data.data == SignerInfo(
        **{
            "fingerprint": "7cf42c8e",
            "key_origin": "m/48'/0'/0'/2'",
            "xpub": "tpubDE5U4jVviWBZ9iXA7ZEpYR8FM1oce2N2Pv16mfVjr7q9WRR2DJva6co8acMLAmhm8kkMJsFMRmaHL8v6rzc81hsvgcVzc3MTSfnrtwYZMMy",
        }
    )
    assert data.data.__dict__ == {
        "fingerprint": "7cf42c8e",
        "key_origin": "m/48h/0h/0h/2h",
        "xpub": "tpubDE5U4jVviWBZ9iXA7ZEpYR8FM1oce2N2Pv16mfVjr7q9WRR2DJva6co8acMLAmhm8kkMJsFMRmaHL8v6rzc81hsvgcVzc3MTSfnrtwYZMMy",
        "derivation_path": None,
        "name": None,
        "first_address": None,
    }


@pytest.mark.parametrize(
    ("s", "expected"),
    [
        (
            "wsh([836da7f8/48h/1h/0h/2h]tpubDFiK2xSmCcRM17KgB65EkNan8iADU9bCu3nsyXgQB7e7YQqbRZ9JX1HTa4GyLMRdpfTEzPkHedy31zkK6G8g4yVTSxcgBBewKctXTGmQq3i/0/*)#vywsl5uc",
            {
                "fingerprint": "836da7f8",
                "key_origin": "m/48h/1h/0h/2h",
                "xpub": "tpubDFiK2xSmCcRM17KgB65EkNan8iADU9bCu3nsyXgQB7e7YQqbRZ9JX1HTa4GyLMRdpfTEzPkHedy31zkK6G8g4yVTSxcgBBewKctXTGmQq3i",
                "derivation_path": "/0/*",
                "network": bdk.Network.TESTNET,
                "data_type": DataType.SignerInfo,
            },
        ),
        (
            "wsh([836da7f8/48h/1h/0h/2h]tpubDFiK2xSmCcRM17KgB65EkNan8iADU9bCu3nsyXgQB7e7YQqbRZ9JX1HTa4GyLMRdpfTEzPkHedy31zkK6G8g4yVTSxcgBBewKctXTGmQq3i/0/*)",
            {
                "fingerprint": "836da7f8",
                "key_origin": "m/48h/1h/0h/2h",
                "xpub": "tpubDFiK2xSmCcRM17KgB65EkNan8iADU9bCu3nsyXgQB7e7YQqbRZ9JX1HTa4GyLMRdpfTEzPkHedy31zkK6G8g4yVTSxcgBBewKctXTGmQq3i",
                "derivation_path": "/0/*",
                "network": bdk.Network.TESTNET,
                "data_type": DataType.SignerInfo,
            },
        ),
        (
            "sh(wsh([836da7f8/48h/1h/0h/1h]tpubDFiK2xSmCcRLxS7HA8vrMGtVP7VS2p6DAoVzUSjwCv3vDUgcPabR4NczzMo557v1f6TtUv9BeqwfCGdWscrE5eL5XBhQyvk5imAhQYwhDVT/0/*))#3qwq8jlr",
            {
                "fingerprint": "836da7f8",
                "key_origin": "m/48h/1h/0h/1h",
                "xpub": "tpubDFiK2xSmCcRLxS7HA8vrMGtVP7VS2p6DAoVzUSjwCv3vDUgcPabR4NczzMo557v1f6TtUv9BeqwfCGdWscrE5eL5XBhQyvk5imAhQYwhDVT",
                "derivation_path": "/0/*",
                "network": bdk.Network.TESTNET,
                "data_type": DataType.SignerInfo,
            },
        ),
        (
            "sh(wsh([836da7f8/48h/1h/0h/1h]tpubDFiK2xSmCcRLxS7HA8vrMGtVP7VS2p6DAoVzUSjwCv3vDUgcPabR4NczzMo557v1f6TtUv9BeqwfCGdWscrE5eL5XBhQyvk5imAhQYwhDVT/0/*))",
            {
                "fingerprint": "836da7f8",
                "key_origin": "m/48h/1h/0h/1h",
                "xpub": "tpubDFiK2xSmCcRLxS7HA8vrMGtVP7VS2p6DAoVzUSjwCv3vDUgcPabR4NczzMo557v1f6TtUv9BeqwfCGdWscrE5eL5XBhQyvk5imAhQYwhDVT",
                "derivation_path": "/0/*",
                "network": bdk.Network.TESTNET,
                "data_type": DataType.SignerInfo,
            },
        ),
        (
            "wsh([ab5a5ac6/48h/0h/0h/2h]xpub6EyZLRdGxHA9GReL45q69wCDCu5JFkXWhPnEuc26TrKxpGtzXvxn5so3i2GHoAw5gSiVQFJsqzxSSw2qGweLBZTont5QtHp8qg4BWunLkAz/0/*)#829xuzmt",
            {
                "fingerprint": "ab5a5ac6",
                "key_origin": "m/48h/0h/0h/2h",
                "xpub": "xpub6EyZLRdGxHA9GReL45q69wCDCu5JFkXWhPnEuc26TrKxpGtzXvxn5so3i2GHoAw5gSiVQFJsqzxSSw2qGweLBZTont5QtHp8qg4BWunLkAz",
                "derivation_path": "/0/*",
                "network": bdk.Network.BITCOIN,
                "data_type": DataType.SignerInfo,
            },
        ),
        (
            "wsh([ab5a5ac6/48h/0h/0h/2h]xpub6EyZLRdGxHA9GReL45q69wCDCu5JFkXWhPnEuc26TrKxpGtzXvxn5so3i2GHoAw5gSiVQFJsqzxSSw2qGweLBZTont5QtHp8qg4BWunLkAz/0/*)",
            {
                "fingerprint": "ab5a5ac6",
                "key_origin": "m/48h/0h/0h/2h",
                "xpub": "xpub6EyZLRdGxHA9GReL45q69wCDCu5JFkXWhPnEuc26TrKxpGtzXvxn5so3i2GHoAw5gSiVQFJsqzxSSw2qGweLBZTont5QtHp8qg4BWunLkAz",
                "derivation_path": "/0/*",
                "network": bdk.Network.BITCOIN,
                "data_type": DataType.SignerInfo,
            },
        ),
        (
            "wpkh([836da7f8/84h/1h/0h]tpubDCnYo7LmgBohcomwFKN8yc6CmCCeirHo4e5Xusx8r7w1cPLsR8WxNSmmJwsKaLao7Kjvan6gdHACMYmG43nHsRSRo7RELrhDx2B9UMcSjBy/<0;1>/*)#tgjn5jxg",
            {
                "fingerprint": "836da7f8",
                "key_origin": "m/84h/1h/0h",
                "xpub": "tpubDCnYo7LmgBohcomwFKN8yc6CmCCeirHo4e5Xusx8r7w1cPLsR8WxNSmmJwsKaLao7Kjvan6gdHACMYmG43nHsRSRo7RELrhDx2B9UMcSjBy",
                "derivation_path": "/<0;1>/*",
                "network": bdk.Network.TESTNET,
                "data_type": DataType.Descriptor,
            },
        ),
        (
            "wpkh([836da7f8/84h/1h/0h]tpubDCnYo7LmgBohcomwFKN8yc6CmCCeirHo4e5Xusx8r7w1cPLsR8WxNSmmJwsKaLao7Kjvan6gdHACMYmG43nHsRSRo7RELrhDx2B9UMcSjBy/<0;1>/*)",
            {
                "fingerprint": "836da7f8",
                "key_origin": "m/84h/1h/0h",
                "xpub": "tpubDCnYo7LmgBohcomwFKN8yc6CmCCeirHo4e5Xusx8r7w1cPLsR8WxNSmmJwsKaLao7Kjvan6gdHACMYmG43nHsRSRo7RELrhDx2B9UMcSjBy",
                "derivation_path": "/<0;1>/*",
                "network": bdk.Network.TESTNET,
                "data_type": DataType.Descriptor,
            },
        ),
        (
            "wpkh([ab5a5ac6/84h/0h/0h]xpub6C3wqvLTaQdN9GXmze5FaBcMiyM4X5Dg5dBvjQhbGpwVvnpqcngNzzP5EqYCTiNFTpMK7SN3JFaSkwsMKuh91dcWebyKUVgkNQAekuFHAnt/<0;1>/*)#s9kzzyud",
            {
                "fingerprint": "ab5a5ac6",
                "key_origin": "m/84h/0h/0h",
                "xpub": "xpub6C3wqvLTaQdN9GXmze5FaBcMiyM4X5Dg5dBvjQhbGpwVvnpqcngNzzP5EqYCTiNFTpMK7SN3JFaSkwsMKuh91dcWebyKUVgkNQAekuFHAnt",
                "derivation_path": "/<0;1>/*",
                "network": bdk.Network.BITCOIN,
                "data_type": DataType.Descriptor,
            },
        ),
        (
            "wpkh([ab5a5ac6/84h/0h/0h]xpub6C3wqvLTaQdN9GXmze5FaBcMiyM4X5Dg5dBvjQhbGpwVvnpqcngNzzP5EqYCTiNFTpMK7SN3JFaSkwsMKuh91dcWebyKUVgkNQAekuFHAnt/<0;1>/*)",
            {
                "fingerprint": "ab5a5ac6",
                "key_origin": "m/84h/0h/0h",
                "xpub": "xpub6C3wqvLTaQdN9GXmze5FaBcMiyM4X5Dg5dBvjQhbGpwVvnpqcngNzzP5EqYCTiNFTpMK7SN3JFaSkwsMKuh91dcWebyKUVgkNQAekuFHAnt",
                "derivation_path": "/<0;1>/*",
                "network": bdk.Network.BITCOIN,
                "data_type": DataType.Descriptor,
            },
        ),
        (
            "sh([75b600b9/45']xpub68kgMRTM3H3bz4ZeCVPSWgJvAJQFCqTfRYv24WwzweGpu9494gb1oeJLmPEaFR87fRfyASha9pKL147Zw2ZCA4SoHjEfuiNqKdiMZ5XAoNX)",
            {
                "fingerprint": "75b600b9",
                "key_origin": "m/45h",
                "xpub": "xpub68kgMRTM3H3bz4ZeCVPSWgJvAJQFCqTfRYv24WwzweGpu9494gb1oeJLmPEaFR87fRfyASha9pKL147Zw2ZCA4SoHjEfuiNqKdiMZ5XAoNX",
                "derivation_path": None,
                "network": bdk.Network.BITCOIN,
                "data_type": DataType.SignerInfo,
            },
        ),
        (
            "tr([0439f926/86'/0'/0']xpub6DUFgM9mxwoMqP525JwVGQnhBtUVT2rXFz9wEdfy8MuZAbUFLWQBJgkmvmVt7gWvYZXoresMFsFvVKc9qSvhFHsBrorb5g9nGPkGy7YJkgT/0/*)",
            {
                "fingerprint": "0439f926",
                "key_origin": "m/86h/0h/0h",
                "xpub": "xpub6DUFgM9mxwoMqP525JwVGQnhBtUVT2rXFz9wEdfy8MuZAbUFLWQBJgkmvmVt7gWvYZXoresMFsFvVKc9qSvhFHsBrorb5g9nGPkGy7YJkgT",
                "derivation_path": "/0/*",
                "network": bdk.Network.BITCOIN,
                "data_type": DataType.Descriptor,
            },
        ),
        (
            "pkh([ff9f466a/44'/1'/0']tpubDDgB8TAzEbPhcj26514bW3efj4F5x9Xni2FiahV9iSnxdr8sjBQr378L5ke1KXMbadBYw5aAUxAKP33j8LD4y1ZRY6cSySfUN6cu832cXiM)",
            {
                "fingerprint": "ff9f466a",
                "key_origin": "m/44h/1h/0h",
                "xpub": "tpubDDgB8TAzEbPhcj26514bW3efj4F5x9Xni2FiahV9iSnxdr8sjBQr378L5ke1KXMbadBYw5aAUxAKP33j8LD4y1ZRY6cSySfUN6cu832cXiM",
                "derivation_path": None,
                "network": bdk.Network.TESTNET,
                "data_type": DataType.Descriptor,
            },
        ),
        (
            "sh(wpkh([836da7f8/49h/1h/0h]tpubDCnYo7LmgBohcomwFKN8yc6CmCCeirHo4e5Xusx8r7w1cPLsR8WxNSmmJwsKaLao7Kjvan6gdHACMYmG43nHsRSRo7RELrhDx2B9UMcSjBy/<0;1>/*))",
            {
                "fingerprint": "836da7f8",
                "key_origin": "m/49h/1h/0h",
                "xpub": "tpubDCnYo7LmgBohcomwFKN8yc6CmCCeirHo4e5Xusx8r7w1cPLsR8WxNSmmJwsKaLao7Kjvan6gdHACMYmG43nHsRSRo7RELrhDx2B9UMcSjBy",
                "derivation_path": "/<0;1>/*",
                "network": bdk.Network.TESTNET,
                "data_type": DataType.Descriptor,
            },
        ),
    ],
)
def test_signer_info_from_wrapped_single_key_descriptors(s, expected):
    signer_info = SignerInfo.from_str(s, expected["network"])
    assert signer_info.fingerprint == expected["fingerprint"]
    assert signer_info.key_origin == expected["key_origin"]
    assert signer_info.xpub == expected["xpub"]
    assert signer_info.derivation_path == expected["derivation_path"]

    data = Data.from_str(s, network=expected["network"])
    assert data.data_type == expected["data_type"]
    if expected["data_type"] == DataType.SignerInfo:
        assert data.data == signer_info


@pytest.mark.parametrize(
    "s",
    [
        "wsh(sortedmulti(2,[836da7f8/48h/1h/0h/2h]tpubDFiK2xSmCcRM17KgB65EkNan8iADU9bCu3nsyXgQB7e7YQqbRZ9JX1HTa4GyLMRdpfTEzPkHedy31zkK6G8g4yVTSxcgBBewKctXTGmQq3i/0/*,[ab5a5ac6/48h/0h/0h/2h]xpub6EyZLRdGxHA9GReL45q69wCDCu5JFkXWhPnEuc26TrKxpGtzXvxn5so3i2GHoAw5gSiVQFJsqzxSSw2qGweLBZTont5QtHp8qg4BWunLkAz/0/*))",
        "wsh(multi(2,[836da7f8/48h/1h/0h/2h]tpubDFiK2xSmCcRM17KgB65EkNan8iADU9bCu3nsyXgQB7e7YQqbRZ9JX1HTa4GyLMRdpfTEzPkHedy31zkK6G8g4yVTSxcgBBewKctXTGmQq3i/0/*,[ab5a5ac6/48h/0h/0h/2h]xpub6EyZLRdGxHA9GReL45q69wCDCu5JFkXWhPnEuc26TrKxpGtzXvxn5so3i2GHoAw5gSiVQFJsqzxSSw2qGweLBZTont5QtHp8qg4BWunLkAz/0/*))",
        "wsh(sortedmulti(2,[0439f926/48'/0'/0'/2']xpub6DkFAXWQ2dHxq2vatrt9qyA3bXYU4ToWQwCHbf5XB2mSTexcHZCeKS1VZYcPoBd5X8yVcbXFHJR9R8UCVpt82VX1VhR28mCyxUFL4r6KFrf/0/*,[a32efffd/48'/0'/0'/2']xpub6EuZLQYmVs16eNnxVEh175kFwJH2bEmVJGobDMjvxafSz9VxY9er5bvrmcLXHdjqmnsvvnuyF1GUG1RxQ17bhR8yvEBJm7LTcNc4vKY7xds/0/*,[95af25ef/48'/0'/0'/2']xpub6EqLWU42dB2QNuQ5w8nCrwq3zwnyGWYQyd3fpu27BcQG8adgTdxoJBonAU6kjcQQKxCzvEfm3e3sp5d4ZKVXXVRQor6PLvbafehtr8QwtgS/0/*))",
        "sh(wpkh(not_a_key))",
        "hello",
    ],
)
def test_signer_info_from_wrapped_single_key_descriptors_reject_invalid_inputs(s):
    with pytest.raises(Exception):
        SignerInfo.from_str(s, bdk.Network.BITCOIN)


@pytest.mark.parametrize(
    ("s", "network", "expected_message"),
    [
        (
            "wpkh([ab5a5ac6/84h/0h/0h]xpub6C3wqvLTaQdN9GXmze5FaBcMiyM4X5Dg5dBvjQhbGpwVvnpqcngNzzP5EqYCTiNFTpMK7SN3JFaSkwsMKuh91dcWebyKUVgkNQAekuFHAnt/<0;1>/*)#s9kzzyud",
            bdk.Network.TESTNET,
            "Expected Network TESTNET, but got Mainnet",
        ),
        (
            "wpkh([836da7f8/84h/1h/0h]tpubDCnYo7LmgBohcomwFKN8yc6CmCCeirHo4e5Xusx8r7w1cPLsR8WxNSmmJwsKaLao7Kjvan6gdHACMYmG43nHsRSRo7RELrhDx2B9UMcSjBy/<0;1>/*)#tgjn5jxg",
            bdk.Network.BITCOIN,
            "Expected Network BITCOIN, but got Testnet",
        ),
        (
            "wsh([ab5a5ac6/48h/0h/0h/2h]xpub6EyZLRdGxHA9GReL45q69wCDCu5JFkXWhPnEuc26TrKxpGtzXvxn5so3i2GHoAw5gSiVQFJsqzxSSw2qGweLBZTont5QtHp8qg4BWunLkAz/0/*)#829xuzmt",
            bdk.Network.TESTNET,
            "Expected tpub... for TESTNET",
        ),
        (
            "wsh([836da7f8/48h/1h/0h/2h]tpubDFiK2xSmCcRM17KgB65EkNan8iADU9bCu3nsyXgQB7e7YQqbRZ9JX1HTa4GyLMRdpfTEzPkHedy31zkK6G8g4yVTSxcgBBewKctXTGmQq3i/0/*)#vywsl5uc",
            bdk.Network.BITCOIN,
            "Expected xpub... for BITCOIN",
        ),
    ],
)
def test_signer_info_from_str_rejects_cross_network_descriptors(s, network, expected_message):
    with pytest.raises(WrongNetwork) as exc_info:
        SignerInfo.from_str(s, network)
    assert str(exc_info.value) == expected_message


def test_ur_passport_multisig_sparrow_signer_info():
    s = '{\n  "p2sh_deriv": "m/45\'",\n  "p2sh": "tpubD9Mz5aj9ECe3FhVj1DPmDnr7BaJdmT9qEsHJB5dMH4oxkNJcGpxUJc7GZmSLJwcbkD6YHSNoqtChe88GYspc7nLgsLvvebn6NJsPP4tBriN",\n  "p2wsh_p2sh_deriv": "m/48\'/1\'/0\'/1\'",\n  "p2wsh_p2sh": "Upub5TRrjLzSsQ1y4Y66eyKFoeLGp7SnHmKDrDM8eAStCd6h9KyeiECLnkMXSCEF6ngAPxiK33rApfKr9wUkhc9q59p7vTy6HQC5NdqLnj6T9Fs",\n  "p2wsh_deriv": "m/48\'/1\'/0\'/2\'",\n  "p2wsh": "Vpub5nG831fN25ZSxj9QNAuGdaiuK6ydVAhLboUny8iayYhHvpb8pFrS611ahsQNMLaqu2e3ZhZAmVhSPkeav8QiwNzLFBQc2z9DgEfFWkFAqCm",\n  "xfp": "95CA6ECC"\n}\n'

    data = Data.from_str(s, network=bdk.Network.TESTNET)
    assert data.data_type == DataType.SignerInfos
    # check conversion to tpub
    assert (
        data.data[1].xpub
        == "tpubDFQC3M6STm3VTegvfaCEokcLwLwWtf7BpurRRdv9Jn9pRjX8n29qiG8qw9EK4aNGBKXf2U9brXq3NpCHxL6ACpCYkchGKFqmt3Lp8YJbpW6"
    )
    assert data.data[1].key_origin == "m/48h/1h/0h/1h"
    assert data.data[1].fingerprint == "95CA6ECC"
