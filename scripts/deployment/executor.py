"""A10: run commands in guests over the system OpenSSH client.

Interface shared with Member B:  Executor.run(device_id, argv, timeout) -> CommandResult
"""
from __future__ import annotations

import shlex
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

SSH_ERROR = 255  # exit status OpenSSH uses for its own failures


@dataclass(frozen=True)
class CommandResult:
    device: str
    argv: tuple[str, ...]
    returncode: int
    stdout: str
    stderr: str
    duration_s: float
    timed_out: bool = False

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and not self.timed_out


class Executor:
    def run(self, device_id: str, argv: list[str], timeout: float = 30,
            input_text: str | None = None) -> CommandResult:
        raise NotImplementedError


class SshExecutor(Executor):
    def __init__(self, hosts: dict[str, str], user: str, key_path: str, known_hosts: str,
                 ssh_command: list[str] | None = None, connect_timeout: int = 5,
                 retries: int = 1, accept_new_host_keys: bool = False):
        self.hosts = dict(hosts)
        self.user = user
        self.key_path = key_path
        self.known_hosts = known_hosts
        self.ssh_command = ssh_command or ["ssh"]
        self.connect_timeout = connect_timeout
        self.retries = retries
        self.accept_new_host_keys = accept_new_host_keys

    def build_command(self, device_id: str, argv: list[str]) -> list[str]:
        if device_id not in self.hosts:
            raise KeyError(f"no address for device {device_id!r}")
        if not argv:
            raise ValueError("argv is empty")
        strict = "accept-new" if self.accept_new_host_keys else "yes"
        options = [
            "BatchMode=yes",
            f"StrictHostKeyChecking={strict}",
            f'UserKnownHostsFile="{Path(self.known_hosts).as_posix()}"',
            f"HostKeyAlias=ipn-{device_id}",
            f"ConnectTimeout={self.connect_timeout}",
            "IdentitiesOnly=yes",
        ]
        command = list(self.ssh_command) + ["-i", self.key_path]
        for option in options:
            command += ["-o", option]
        # ssh hands the remote side one string, so quote every argument.
        return command + [f"{self.user}@{self.hosts[device_id]}", shlex.join(argv)]

    def run(self, device_id, argv, timeout=30, input_text=None):
        command = self.build_command(device_id, argv)
        attempt = 0
        while True:
            started = time.monotonic()
            try:
                done = subprocess.run(
                    command, capture_output=True, timeout=timeout,
                    input=None if input_text is None else input_text.encode("utf-8"),
                    stdin=subprocess.DEVNULL if input_text is None else None)
            except subprocess.TimeoutExpired:
                return CommandResult(device_id, tuple(argv), SSH_ERROR, "", f"timeout after {timeout}s",
                                     time.monotonic() - started, timed_out=True)
            result = CommandResult(
                device_id, tuple(argv), done.returncode,
                done.stdout.decode("utf-8", "replace"), done.stderr.decode("utf-8", "replace"),
                time.monotonic() - started)
            # Retry only connection failures: the remote command never started.
            if result.returncode != SSH_ERROR or attempt >= self.retries:
                return result
            attempt += 1
