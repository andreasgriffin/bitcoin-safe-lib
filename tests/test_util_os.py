import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from bitcoin_safe_lib import util_os


@pytest.mark.parametrize("desktop", ["KDE", "GNOME"])
@pytest.mark.parametrize("success", [True, False])
def test_reveal_flatpak(monkeypatch, tmp_path, desktop, success):
    filename = tmp_path / "wallet # ü.wallet"
    monkeypatch.setattr(util_os.platform, "system", lambda: "Linux")
    monkeypatch.setattr(Path, "is_file", lambda self: self == Path("/.flatpak-info"))
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", desktop)
    portal = Mock(return_value=success)
    popen = Mock()
    monkeypatch.setattr(util_os, "_reveal_via_portal", portal)
    monkeypatch.setattr(util_os.subprocess, "Popen", popen)

    util_os.show_file_in_explorer(filename)

    portal.assert_called_once_with(filename)
    if success:
        popen.assert_not_called()
    else:
        popen.assert_called_once_with(["xdg-open", filename.parent])


@pytest.mark.parametrize(
    ("system", "desktop", "command", "linux"),
    [
        ("Windows", "KDE", ["explorer", "/select,", "file"], False),
        ("Darwin", "KDE", ["open", "-R", "file"], False),
        ("Linux", "KDE", ["dolphin", "--select", "file"], True),
        ("Linux", "GNOME", ["xdg-open", "parent"], True),
    ],
)
def test_reveal_native(monkeypatch, tmp_path, system, desktop, command, linux):
    filename = tmp_path / "wallet.wallet"
    monkeypatch.setattr(util_os.platform, "system", lambda: system)
    monkeypatch.setattr(Path, "is_file", lambda self: False)
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", desktop)
    popen = Mock()
    monkeypatch.setattr(util_os.subprocess, "Popen", popen)
    env = {"LD_LIBRARY_PATH": "/usr/lib"}
    monkeypatch.setattr(util_os, "linux_env", lambda: env)

    util_os.show_file_in_explorer(filename)

    command = [filename if arg == "file" else filename.parent if arg == "parent" else arg for arg in command]
    popen.assert_called_once_with(command, **({"env": env} if linux else {}))


@pytest.mark.parametrize("reply_type", ["reply", "error"])
def test_portal_request(monkeypatch, tmp_path, reply_type):
    filename = tmp_path / "wallet # ü.wallet"
    filename.touch()
    message, bus, descriptor = Mock(), Mock(), Mock()
    bus.call.return_value.type.return_value = reply_type
    fds = []

    def make_descriptor(fd):
        assert os.fstat(fd).st_ino == filename.stat().st_ino
        fds.append(fd)
        return descriptor

    create = Mock(return_value=message)
    monkeypatch.setitem(
        sys.modules,
        "PyQt6.QtDBus",
        SimpleNamespace(
            QDBus=SimpleNamespace(CallMode=SimpleNamespace(Block="block")),
            QDBusConnection=SimpleNamespace(sessionBus=lambda: bus),
            QDBusMessage=SimpleNamespace(
                createMethodCall=create, MessageType=SimpleNamespace(ReplyMessage="reply")
            ),
            QDBusUnixFileDescriptor=make_descriptor,
        ),
    )

    assert util_os._reveal_via_portal(filename) is (reply_type == "reply")
    create.assert_called_once_with(
        "org.freedesktop.portal.Desktop",
        "/org/freedesktop/portal/desktop",
        "org.freedesktop.portal.OpenURI",
        "OpenDirectory",
    )
    message.setArguments.assert_called_once_with(["", descriptor, {}])
    bus.call.assert_called_once_with(message, "block", 3000)
    with pytest.raises(OSError):
        os.fstat(fds[0])


def test_portal_unavailable(monkeypatch, tmp_path):
    monkeypatch.setitem(sys.modules, "PyQt6.QtDBus", None)
    assert not util_os._reveal_via_portal(tmp_path / "wallet.wallet")


def test_portal_missing_file(tmp_path):
    assert not util_os._reveal_via_portal(tmp_path / "missing.wallet")
