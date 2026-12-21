"""Mock tests for the deployer and the VirtualBox guards. They prove code logic only."""
import tempfile
import unittest
from pathlib import Path

from scripts.deployment.deployer import Deployer, DeployError
from scripts.deployment.executor import CommandResult, Executor
from scripts.deployment.inventory import load_inventory
from scripts.deployment.settings import Settings
from scripts.virtualbox import provision
from scripts.virtualbox.vbox import SafetyError, State, VBox, VBoxError

INV = load_inventory()


class FakeGuest(Executor):
    def __init__(self, files=None, fail=None):
        self.files, self.fail, self.calls = dict(files or {}), fail, []

    def run(self, device_id, argv, timeout=30, input_text=None):
        self.calls.append(argv)
        code, out = 0, ""
        if argv[:2] == ["sudo", "cat"]:
            code, out = (0, self.files[argv[2]]) if argv[2] in self.files else (1, "")
        elif argv[:2] == ["sudo", "tee"]:
            self.files[argv[2]] = input_text
        elif argv[:2] == ["sudo", "cp"]:
            self.files[argv[-1]] = self.files[argv[-2]]
        elif argv[:2] == ["sudo", "rm"]:
            self.files.pop(argv[-1], None)
        elif self.fail and self.fail(argv, self.files):
            code = 1
        return CommandResult(device_id, tuple(argv), code, out, "boom" if code else "", 0.0)


class DeployerTests(unittest.TestCase):
    FILES = {"/etc/frr/frr.conf": "new\n"}

    def test_second_deploy_changes_nothing(self):
        guest = FakeGuest()
        Deployer(guest).apply("R1", self.FILES)
        guest.calls.clear()
        change = Deployer(guest).apply("R1", self.FILES)
        self.assertEqual(change.changed, [])
        self.assertTrue(all(c[:2] == ["sudo", "cat"] for c in guest.calls))

    def test_dry_run_only_reads(self):
        guest = FakeGuest()
        Deployer(guest).apply("R1", self.FILES, dry_run=True)
        self.assertEqual(guest.files, {})

    def test_failed_apply_restores_the_backup(self):
        guest = FakeGuest({"/etc/frr/frr.conf": "old\n"},
                          fail=lambda argv, files: "is-active" in argv
                          and files["/etc/frr/frr.conf"] == "new\n")
        with self.assertRaisesRegex(DeployError, "previous files restored"):
            Deployer(guest).apply("R1", self.FILES)
        self.assertEqual(guest.files["/etc/frr/frr.conf"], "old\n")

    def test_syntax_error_leaves_the_guest_untouched(self):
        guest = FakeGuest({"/etc/frr/frr.conf": "old\n"}, fail=lambda argv, files: "-C" in argv)
        with self.assertRaises(DeployError):
            Deployer(guest).apply("R1", self.FILES)
        self.assertEqual(guest.files["/etc/frr/frr.conf"], "old\n")


class FakeVBox(VBox):
    def __init__(self, vms=None, fail_on=None):
        super().__init__("VBoxManage", log=lambda *_: None)
        self.vms, self.fail_on, self.changes = dict(vms or {"ipn-golden": "g"}), fail_on, []

    def list_vms(self):
        return dict(self.vms)

    def info(self, vm):
        return {"VMState": "poweroff"}

    def change(self, args, timeout=600):
        self.changes.append(args)
        if self.fail_on and self.fail_on(args):
            raise VBoxError("boom")
        if args[0] == "clonevm":
            name = args[args.index("--name") + 1]
            self.vms[name] = "uuid-" + name
        if args[0] == "unregistervm":
            del self.vms[args[1]]
        return ""


class ProvisionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.mkdtemp()
        self.settings = Settings(vm_dir=folder)
        self.state = State(Path(folder) / "state.json")

    def test_nic_arguments(self):
        args = provision.nic_arguments(INV, self.settings, "R2", cables_on=False)
        text = " ".join(args)
        self.assertIn("--intnet5 ipn-L04", text)
        self.assertIn("--cableconnected1 on", text)
        self.assertIn("--cableconnected5 off", text)
        self.assertIn("--nic6 none", text)

    def test_failure_removes_only_vms_created_in_this_run(self):
        vbox = FakeVBox({"ipn-golden": "g", "old-lab": "x"},
                        fail_on=lambda a: a[:2] == ["modifyvm", "ipn-R2"])
        with self.assertRaises(VBoxError):
            provision.provision(vbox, self.state, INV, self.settings, "igp", log=lambda *_: None)
        self.assertEqual(set(vbox.vms), {"ipn-golden", "old-lab"})

    def test_refuses_a_vm_it_did_not_create(self):
        vbox = FakeVBox({"ipn-golden": "g", "ipn-R1": "someone-else"})
        with self.assertRaises(SafetyError):
            provision.provision(vbox, self.state, INV, self.settings, "igp", log=lambda *_: None)
        self.assertEqual(vbox.changes, [])

    def test_start_order_covers_every_device_once(self):
        flat = [d for batch in provision.START_ORDER for d in batch]
        self.assertEqual(sorted(flat), sorted(INV.devices))
        self.assertTrue(all(len(batch) <= 3 for batch in provision.START_ORDER))


if __name__ == "__main__":
    unittest.main()
