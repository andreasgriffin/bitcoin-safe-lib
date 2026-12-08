import bdkpython as bdk
import pytest

from bitcoin_safe_lib.bitcoin_data.data import Data, DataType


@pytest.mark.parametrize(
    ("data_type", "value"),
    [
        ("LabelsBip329", '{"type":"tx","ref":"abc","label":"example"}'),
        ("SignMessageRequest", '{"msg":"test message", "subpath":"m/84h/0h/0h/0/10", "addr_fmt":"p2wpkh"}'),
        ("Txid", "f91d0a8a78462bc59398f2c5d7a84fcff491c26ba54c4833478b202796c8aafd"),
    ],
)
def test_saved_data_roundtrip(data_type: str, value: str) -> None:
    saved = {"data": value, "data_type": data_type}
    parsed = Data.from_dump(saved, network=bdk.Network.REGTEST)

    assert parsed.data_type == DataType[data_type]
    assert Data.from_dump(parsed.dump(), network=bdk.Network.REGTEST).dump() == parsed.dump()
