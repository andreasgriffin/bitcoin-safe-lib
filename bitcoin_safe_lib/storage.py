#
# Bitcoin Safe
# Copyright (C) 2023-2026 Andreas Griffin
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of version 3 of the GNU General Public License as
# published by the Free Software Foundation.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see https://www.gnu.org/licenses/gpl-3.0.html
#
# The above copyright notice and this permission notice shall be
# included in all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
# EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
# MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
# NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS
# BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN
# ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN
# CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
#

from __future__ import annotations

import enum
import json
import logging
import os

# from https://stackoverflow.com/questions/2490334/simple-way-to-encode-a-string-according-to-a-password
import secrets
import tempfile
from abc import abstractmethod
from base64 import b64decode
from base64 import urlsafe_b64decode as b64d
from base64 import urlsafe_b64encode as b64e
from binascii import Error as BinasciiError
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any, ClassVar, Protocol, TypeAlias, TypeGuard, TypeVar

import bdkpython as bdk
from cryptography.fernet import Fernet
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from bitcoin_safe_lib.util import time_logger

from .util import fast_version

T = TypeVar("T", bound="BaseSaveableClass")
ClassArgs: TypeAlias = dict[str, Any]  # noqa: UP040
ClassKwargs: TypeAlias = dict[str, ClassArgs]  # noqa: UP040
KnownClasses: TypeAlias = dict[str, type[Any]]  # noqa: UP040


class SupportsFromDumpClass(Protocol):
    known_classes: ClassVar[KnownClasses]

    @classmethod
    def from_dump(cls, dct: dict[str, Any], class_kwargs: ClassKwargs | None = None) -> Any: ...


logger = logging.getLogger(__name__)


MIN_ENCRYPTED_PAYLOAD_SIZE = 16 + 4 + 1
MAX_ENCRYPT_ITERATIONS = 1_000_000
ASCII_WHITESPACE = b" \t\n\r\f\v"


class StorageDecryptError(Exception):
    """Raised when an encrypted storage payload is malformed."""


def varnames(method: Callable) -> Iterable[str]:
    """Varnames."""
    return method.__code__.co_varnames[: method.__code__.co_argcount]


def filtered_dict(d: dict, allowed_keys: Iterable[str]) -> dict:
    """Filtered dict."""
    return {k: v for k, v in d.items() if k in allowed_keys}


def filtered_for_init(d: dict, cls: type[Any]) -> dict:
    """Filtered for init."""
    return filtered_dict(d, varnames(cls.__init__))


class Encrypt:
    @staticmethod
    def _invalid_encrypted_payload() -> StorageDecryptError:
        return StorageDecryptError("Invalid encrypted payload")

    @classmethod
    def _parse_encrypted_payload(cls, token: bytes) -> tuple[bytes, int, bytes]:
        try:
            decoded = b64decode(token.strip(ASCII_WHITESPACE), altchars=b"-_", validate=True)
        except (BinasciiError, ValueError) as e:
            raise cls._invalid_encrypted_payload() from e

        if len(decoded) < MIN_ENCRYPTED_PAYLOAD_SIZE:
            raise cls._invalid_encrypted_payload()

        salt = decoded[:16]
        iteration_bytes = decoded[16:20]
        encrypted_message = decoded[20:]
        iterations = int.from_bytes(iteration_bytes, "big")
        if not 1 <= iterations <= MAX_ENCRYPT_ITERATIONS:
            raise cls._invalid_encrypted_payload()

        return salt, iterations, b64e(encrypted_message)

    @classmethod
    def is_encrypted_payload(cls, token: bytes) -> bool:
        try:
            cls._parse_encrypted_payload(token)
        except StorageDecryptError:
            return False
        return True

    def _derive_key(self, password: bytes, salt: bytes, iterations: int) -> bytes:
        """Derive a secret key from a given password and salt."""
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA512(),
            length=32,
            salt=salt,
            iterations=iterations,
            backend=default_backend(),
        )
        return b64e(kdf.derive(password))

    def password_encrypt(self, message: bytes, password: str, iterations: int = 100_000) -> bytes:
        """Password encrypt."""
        salt = secrets.token_bytes(16)
        key = self._derive_key(password.encode(), salt, iterations)
        return b64e(
            b"%b%b%b"
            % (
                salt,
                iterations.to_bytes(4, "big"),
                b64d(Fernet(key).encrypt(message)),
            )
        )

    def password_decrypt(self, token: bytes, password: str) -> bytes:
        """Password decrypt."""
        salt, iterations, token = self._parse_encrypted_payload(token)
        key = self._derive_key(password.encode(), salt, iterations)
        return Fernet(key).decrypt(token)


class Storage:
    def __init__(self) -> None:
        """Initialize instance."""
        self.encrypt = Encrypt()

    @staticmethod
    def _fsync_directory(directory: Path) -> None:
        """Flush the parent directory so the os.replace rename survives a crash or power loss.

        fsync() on the temp file only guarantees the file contents are on disk; on POSIX
        filesystems the directory entry pointing the wallet filename to the new file may
        still be buffered in memory until the directory itself is fsynced.
        """
        if os.name != "posix":
            return
        try:
            dir_fd = os.open(directory, os.O_RDONLY)
        except OSError:
            return
        try:
            os.fsync(dir_fd)
        except OSError:
            # Some filesystems (e.g. certain network mounts) do not support fsync on directories.
            pass
        finally:
            os.close(dir_fd)

    def save(self, message: str, filename: str, password: str | None = None) -> None:
        """Save message atomically so a failed write never truncates the target file."""
        token = self.encrypt.password_encrypt(message.encode(), password) if password else message.encode()
        target_path = Path(filename)
        directory = target_path.parent
        tmp_path: Path | None = None
        try:
            # Write to a temp file in the same directory so os.replace is atomic on the same filesystem.
            with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=directory,
                prefix=f".{target_path.name}.",
                suffix=".tmp",
                delete=False,
            ) as tmp_file:
                tmp_path = Path(tmp_file.name)
                tmp_file.write(token)
                tmp_file.flush()
                os.fsync(tmp_file.fileno())
            os.replace(tmp_path, target_path)
            tmp_path = None
        finally:
            if tmp_path is not None:
                try:
                    tmp_path.unlink()
                except OSError:
                    pass
        self._fsync_directory(directory)

    @classmethod
    def has_password(cls, filename: str) -> bool:
        """Has password."""
        with open(filename, "rb") as f:
            token = f.read()

        # WHITESPACE contains all standard ASCII whitespace bytes:
        #  - space        (0x20)
        #  - tab          (\t)
        #  - newline      (\n)
        #  - carriage rtn (\r)
        #  - form feed    (\f)
        #  - vertical tab (\v)
        stripped_token = token.strip(ASCII_WHITESPACE)
        if stripped_token.startswith(b"{") and stripped_token.endswith(b"}"):
            return False
        return Encrypt.is_encrypted_payload(token)

    def load(self, filename: str, password: str | None = None) -> str:
        """Load."""
        with open(filename, "rb") as f:
            token = f.read()

        if not password:
            logger.debug(f"Opening {filename} without password")
            return token.decode()
        else:
            logger.debug(f"Decrypting {filename}")
            return self.encrypt.password_decrypt(token, password).decode()


class ClassSerializer:
    @staticmethod
    def _is_saveable_class(obj_cls: type[Any]) -> TypeGuard[type[SupportsFromDumpClass]]:
        return issubclass(obj_cls, BaseSaveableClass)

    @staticmethod
    def _is_enum_class(obj_cls: type[Any]) -> TypeGuard[type[enum.Enum]]:
        return issubclass(obj_cls, enum.Enum)

    @staticmethod
    def _merge_class_kwargs(dct: dict[str, Any], cls_string: str, extra_kwargs: ClassArgs) -> dict[str, Any]:
        duplicate_keys = sorted(set(dct).intersection(extra_kwargs))
        if duplicate_keys:
            logger.error(
                f"Duplicate deserialization keys for {cls_string=}; keeping values from dct. {duplicate_keys=}"
            )

        merged_dct = extra_kwargs.copy()
        merged_dct.update(dct)
        return merged_dct

    @classmethod
    def general_deserializer(
        cls, known_classes: KnownClasses, class_kwargs: ClassKwargs
    ) -> Callable[[dict[str, Any]], Any]:
        """General deserializer."""

        def deserializer(dct: dict[str, Any]) -> Any:
            """Deserializer."""
            cls_string = dct.get("__class__")  # e.g. KeyStore
            if cls_string:
                if cls_string in known_classes:
                    obj_cls = known_classes.get(cls_string)
                    if obj_cls and cls._is_saveable_class(obj_cls):
                        if extra_class_kwargs := class_kwargs.get(cls_string):
                            dct = cls._merge_class_kwargs(dct, cls_string, extra_class_kwargs)
                        return obj_cls.from_dump(dct, class_kwargs=class_kwargs)
                    else:
                        raise Exception(f"{obj_cls} doesnt have a from_dump classmethod.")
                else:
                    dct.clear()
                    logger.error(
                        f"{cls_string} not in known_classes {known_classes}. "
                        f"The {cls_string} data will be dropped."
                    )
                    logger.debug(
                        f"""{cls_string} not in known_classes {known_classes}."""
                        """Did you add the following to the child class?
                                            VERSION = "0.0.1"
                                            known_classes = {
                                                **BaseSaveableClass.known_classes,
                                            }"""
                        f"""And did you add
                                       "cls_string":{cls_string}
                                       to the parent BaseSaveableClass ?"""
                    )
            elif dct.get("__enum__"):
                obj_cls = known_classes.get(dct["name"])
                if obj_cls and cls._is_enum_class(obj_cls) and dct["value"] in obj_cls.__members__:
                    return obj_cls[dct["value"]]
                else:
                    logger.exception(f"Could not deserialize {obj_cls}({dct.get('value')}).")

            # For normal cases, json.loads will handle default JSON data types
            # No need to use json.Decoder here, just return the dictionary as-is
            return dct

        return deserializer

    @classmethod
    def general_serializer(cls, obj):
        """General serializer."""
        if isinstance(obj, enum.Enum):
            return {"__enum__": True, "name": obj.__class__.__name__, "value": obj.name}
        if isinstance(obj, BaseSaveableClass):
            return obj.dump()
        # Fall back to the default JSON serializer
        return json.JSONEncoder().default(obj)


class BaseSaveableClass:
    known_classes: KnownClasses = {"Network": bdk.Network}
    VERSION = "0.0.0"
    _version_from_dump: str | None = None

    @staticmethod
    def cls_kwargs(*args, **kwargs) -> ClassArgs:
        return {}

    @abstractmethod
    def dump(self) -> dict:
        "Returns the dict"
        d = {}
        d["__class__"] = self.__class__.__name__
        d["VERSION"] = self.VERSION
        return d

    @classmethod
    def from_dump_migration(cls, dct: dict[str, Any]):
        """From dump migration."""
        cls._version_from_dump = dct["VERSION"]

        # now the version is newest, so it can be deleted from the dict
        if "VERSION" in dct:
            del dct["VERSION"]
        return dct

    @classmethod
    def from_dump_downgrade_migration(cls, dct: dict[str, Any]):
        "this class can be overwritten in child classes"
        return dct

    @classmethod
    def _from_dump(cls, dct: dict[str, Any], class_kwargs: ClassArgs | None = None):
        """From dump."""
        assert dct.get("__class__") == cls.__name__
        del dct["__class__"]

        if fast_version(cls.VERSION) < fast_version(str(dct.get("VERSION", 0))):
            dct = cls.from_dump_downgrade_migration(dct)

        if fast_version(cls.VERSION) > fast_version(str(dct.get("VERSION", 0))):
            dct = cls.from_dump_migration(dct)

        if "VERSION" in dct:
            del dct["VERSION"]

        if class_kwargs:
            dct.update(class_kwargs)

    @classmethod
    @abstractmethod
    def from_dump(cls, dct: dict[str, Any], class_kwargs: ClassKwargs | None = None):
        """From dump."""
        raise NotImplementedError()

    def clone(self: T, class_kwargs: ClassKwargs | None = None) -> T:
        """Clone."""
        return self._from_dumps(self.dumps(), class_kwargs=class_kwargs)

    @time_logger
    def save(self, filename: Path | str, password: str | None = None):
        "Saves the json dumps to a file"
        directory = os.path.dirname(str(filename))
        # Create the directories
        if directory:
            os.makedirs(directory, exist_ok=True)

        storage = Storage()
        storage.save(
            self.dumps(),
            str(filename),
            password=password,
        )

    # def __str__(self) -> str:
    #     return self.dumps()

    @classmethod
    def dumps_object(cls, o: object, indent=None) -> str:
        "Returns the json representation (recursively)"
        return json.dumps(
            o,
            default=ClassSerializer.general_serializer,
            indent=indent,
            sort_keys=True,
        )

    def dumps(self, indent=None) -> str:
        "Returns the json representation (recursively)"
        return self.dumps_object(self, indent=indent)

    @staticmethod
    def _flatten_known_classes(known_classes: KnownClasses) -> KnownClasses:
        "Recursively extends the dict to includes all known_classes of known_classes"
        known_classes = known_classes.copy()
        for known_class in list(known_classes.values()):
            if issubclass(known_class, BaseSaveableClass):
                known_classes.update(BaseSaveableClass._flatten_known_classes(known_class.known_classes))
        return known_classes

    @classmethod
    def get_known_classes(cls) -> KnownClasses:
        "Gets a flattened list of known classes that a json deserializer needs to interpet all objects"
        return BaseSaveableClass._flatten_known_classes({cls.__name__: cls})

    @classmethod
    @time_logger
    def _from_dumps(cls, json_string: str, class_kwargs: ClassKwargs | None = None):
        return json.loads(
            json_string,
            object_hook=ClassSerializer.general_deserializer(
                cls.get_known_classes(), class_kwargs=class_kwargs if class_kwargs else {}
            ),
        )

    @classmethod
    @time_logger
    def _from_file(cls, filename: str, password: str | None = None, class_kwargs: ClassKwargs | None = None):
        """Loads the class from a file. This offers the option of add class_kwargs args.

        Args:
            filename (str): _description_
            password (Optional[str], optional): _description_. Defaults to None.
            class_kwargs (_type_, optional):
                example:
                    class_kwargs= {'Wallet':{'config':config}}.
                Defaults to None.

        Returns:
            _type_: _description_
        """
        storage = Storage()
        json_string = cls.file_migration(storage.load(filename, password=password))
        return cls._from_dumps(json_string=json_string, class_kwargs=class_kwargs)

    @classmethod
    def file_migration(cls, file_content: str):
        "this class can be overwritten in child classes"
        return file_content


class SaveAllClass(BaseSaveableClass):
    def dump(self):
        """Dump."""
        d = super().dump()
        d.update(self.__dict__.copy())
        return d

    @classmethod
    def from_dump(cls, dct: dict, class_kwargs: ClassKwargs | None = None):
        """From dump."""
        super()._from_dump(dct, class_kwargs=class_kwargs)
        return cls(**filtered_for_init(dct, cls))
