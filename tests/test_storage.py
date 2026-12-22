import errno
import logging
import os
import tempfile
from base64 import urlsafe_b64encode as b64e

import pytest
from cryptography.fernet import InvalidToken

from bitcoin_safe_lib.storage import Encrypt, SaveAllClass, Storage, StorageDecryptError


class ExampleSaveable(SaveAllClass):
    VERSION = "1.0.0"

    def __init__(self, value: str, optional: str | None = None) -> None:
        self.value = value
        self.optional = optional


def test_from_dumps_prefers_dct_values_over_class_kwargs(caplog) -> None:
    json_string = (
        '{"__class__":"ExampleSaveable","VERSION":"1.0.0","value":"from_dct","optional":"from_json"}'
    )

    with caplog.at_level(logging.ERROR, logger="bitcoin_safe_lib.storage"):
        obj = ExampleSaveable._from_dumps(
            json_string,
            class_kwargs={"ExampleSaveable": {"value": "from_kwargs", "extra": "unused"}},
        )

    assert obj.value == "from_dct"
    assert obj.optional == "from_json"
    assert "Duplicate deserialization keys" in caplog.text
    assert "ExampleSaveable" in caplog.text
    assert "value" in caplog.text


def make_payload(iterations: int, encrypted_message: bytes = b"x") -> bytes:
    return b64e((b"s" * 16) + iterations.to_bytes(4, "big") + encrypted_message)


def test_password_encrypt_decrypt_round_trip() -> None:
    encrypt = Encrypt()

    token = encrypt.password_encrypt(b"secret", "pw")

    assert encrypt.password_decrypt(token, "pw") == b"secret"


@pytest.mark.parametrize("wrapper", [b"  %b  ", b"\t%b\t", b"\n%b\n", b" \t\n%b\n\t "])
def test_password_decrypt_strips_outer_whitespace(wrapper: bytes) -> None:
    encrypt = Encrypt()
    token = encrypt.password_encrypt(b"secret", "pw")

    wrapped_token = wrapper % token

    assert encrypt.password_decrypt(wrapped_token, "pw") == b"secret"


@pytest.mark.parametrize(
    ("token", "label"),
    [
        (b"", "empty"),
        (b'{"foo": 1', "truncated json"),
        (b"AAAA", "short base64"),
        (b"!!!", "invalid base64"),
        (make_payload(0), "zero iterations"),
        (make_payload(1_000_001), "too many iterations"),
    ],
)
def test_password_decrypt_rejects_malformed_payloads(token: bytes, label: str) -> None:
    encrypt = Encrypt()

    with pytest.raises(StorageDecryptError, match="Invalid encrypted payload"):
        encrypt.password_decrypt(token, "pw")


def test_password_decrypt_wrong_password_raises_invalid_token() -> None:
    encrypt = Encrypt()
    token = encrypt.password_encrypt(b"secret", "pw")

    with pytest.raises(InvalidToken):
        encrypt.password_decrypt(token, "wrong")


def test_has_password_detects_plaintext_and_encrypted_files(tmp_path) -> None:
    plaintext = tmp_path / "plain.wallet"
    truncated = tmp_path / "truncated.wallet"
    encrypted = tmp_path / "encrypted.wallet"
    encrypted_with_whitespace = tmp_path / "encrypted_with_whitespace.wallet"

    plaintext.write_text('{"foo": 1}')
    truncated.write_bytes(b'{"foo": 1')
    encrypted_token = Encrypt().password_encrypt(b"secret", "pw")
    encrypted.write_bytes(encrypted_token)
    encrypted_with_whitespace.write_bytes(b" \t\n" + encrypted_token + b"\n\t ")

    assert not Storage.has_password(str(plaintext))
    assert not Storage.has_password(str(truncated))
    assert Storage.has_password(str(encrypted))
    assert Storage.has_password(str(encrypted_with_whitespace))


def test_load_decrypts_encrypted_file_wrapped_in_whitespace(tmp_path) -> None:
    encrypted = tmp_path / "encrypted_with_whitespace.wallet"
    encrypted_token = Encrypt().password_encrypt(b"secret", "pw")
    encrypted.write_bytes(b" \t\n" + encrypted_token + b"\n\t ")

    assert Storage().load(str(encrypted), password="pw") == "secret"


def test_save_overwrites_atomically_and_leaves_no_temp_files(tmp_path) -> None:
    wallet_file = tmp_path / "test.wallet"
    storage = Storage()

    storage.save('{"version": 1}', str(wallet_file))
    assert storage.load(str(wallet_file)) == '{"version": 1}'

    storage.save('{"version": 2}', str(wallet_file), password="pw")
    assert storage.load(str(wallet_file), password="pw") == '{"version": 2}'

    assert sorted(p.name for p in tmp_path.iterdir()) == ["test.wallet"]


def test_save_preserves_existing_file_when_disk_full_on_write(tmp_path, monkeypatch) -> None:
    wallet_file = tmp_path / "test.wallet"
    original_content = '{"wallet": "original"}'
    wallet_file.write_text(original_content)

    real_named_temporary_file = tempfile.NamedTemporaryFile

    class FailingWriteFile:
        def __init__(self, wrapped) -> None:
            self._wrapped = wrapped
            self.name = wrapped.name

        def __enter__(self):
            self._wrapped.__enter__()
            return self

        def __exit__(self, exc_type, exc, tb):
            return self._wrapped.__exit__(exc_type, exc, tb)

        def write(self, data: bytes) -> int:
            raise OSError(errno.ENOSPC, "No space left on device")

        def flush(self) -> None:
            self._wrapped.flush()

        def fileno(self) -> int:
            return self._wrapped.fileno()

    def failing_temp_file(*args, **kwargs):
        return FailingWriteFile(real_named_temporary_file(*args, **kwargs))

    monkeypatch.setattr(tempfile, "NamedTemporaryFile", failing_temp_file)

    with pytest.raises(OSError) as exc_info:
        Storage().save('{"wallet": "updated"}', str(wallet_file))

    assert exc_info.value.errno == errno.ENOSPC
    assert wallet_file.read_text() == original_content
    assert sorted(p.name for p in tmp_path.iterdir()) == ["test.wallet"]


def test_save_preserves_existing_file_when_disk_full_on_fsync(tmp_path, monkeypatch) -> None:
    wallet_file = tmp_path / "test.wallet"
    original_content = '{"wallet": "original"}'
    wallet_file.write_text(original_content)

    def failing_fsync(fd: int) -> None:
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(os, "fsync", failing_fsync)

    with pytest.raises(OSError) as exc_info:
        Storage().save('{"wallet": "updated"}', str(wallet_file))

    assert exc_info.value.errno == errno.ENOSPC
    assert wallet_file.read_text() == original_content
    assert sorted(p.name for p in tmp_path.iterdir()) == ["test.wallet"]


def test_save_failure_on_new_file_leaves_no_empty_or_temp_file(tmp_path, monkeypatch) -> None:
    wallet_file = tmp_path / "new.wallet"

    def failing_fsync(fd: int) -> None:
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(os, "fsync", failing_fsync)

    with pytest.raises(OSError) as exc_info:
        Storage().save('{"wallet": "new"}', str(wallet_file))

    assert exc_info.value.errno == errno.ENOSPC
    assert not wallet_file.exists()
    assert list(tmp_path.iterdir()) == []


def test_save_bare_filename_in_cwd(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    storage = Storage()

    storage.save('{"wallet": "bare"}', "bare.wallet")

    assert (tmp_path / "bare.wallet").read_text() == '{"wallet": "bare"}'
    assert sorted(p.name for p in tmp_path.iterdir()) == ["bare.wallet"]
