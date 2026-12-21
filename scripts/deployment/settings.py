"""Per-laptop settings in .local/config.json (ignored by Git). Template: configs/hosts/config.example.json."""
from __future__ import annotations

import json
import os
import shutil
from dataclasses import dataclass, fields
from pathlib import Path

from .inventory import REPO_ROOT

LOCAL_DIR = REPO_ROOT / ".local"
CONFIG_FILE = LOCAL_DIR / "config.json"


class SettingsError(Exception):
    pass


@dataclass
class Settings:
    lab_id: str = "ipn-lab"
    vboxmanage: str = ""                 # empty: search PATH and the VirtualBox install dir
    vm_dir: str = ""                     # folder that receives the linked clones
    golden_vm: str = "ipn-golden"
    golden_snapshot: str = "golden-local"
    hostonly_adapter: str = "VirtualBox Host-Only Ethernet Adapter"
    nic_type: str = "virtio"
    ssh_user: str = "ipnet"
    ssh_key: str = "~/.ssh/ipnet_ed25519"
    known_hosts: str = str(LOCAL_DIR / "known_hosts")
    state_file: str = str(LOCAL_DIR / "state.json")

    def key_path(self) -> str:
        return os.path.expanduser(self.ssh_key)

    def find_vboxmanage(self) -> str | None:
        if self.vboxmanage:
            return self.vboxmanage if Path(self.vboxmanage).is_file() else None
        found = shutil.which("VBoxManage")
        if found:
            return found
        for variable in ("VBOX_MSI_INSTALL_PATH", "VBOX_INSTALL_PATH"):
            candidate = Path(os.environ.get(variable, "")) / "VBoxManage.exe"
            if os.environ.get(variable) and candidate.is_file():
                return str(candidate)
        candidate = Path(os.environ.get("ProgramFiles", "")) / "Oracle" / "VirtualBox" / "VBoxManage.exe"
        return str(candidate) if candidate.is_file() else None


def load_settings(path: Path = CONFIG_FILE) -> Settings:
    if not path.is_file():
        return Settings()
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise SettingsError(f"{path.name}: {exc}") from None
    known = {f.name for f in fields(Settings)}
    unknown = {k for k in data if not k.startswith("_")} - known
    if unknown:
        raise SettingsError(f"{path.name}: unknown keys {sorted(unknown)}")
    return Settings(**{k: v for k, v in data.items() if k in known and v != ""})
