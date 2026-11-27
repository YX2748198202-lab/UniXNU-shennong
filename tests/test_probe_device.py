import importlib.util
import json
from pathlib import Path
import subprocess
import unittest

spec = importlib.util.spec_from_file_location("probe", Path(__file__).parents[1] / "scripts/probe-device.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


def response(stdout="", stderr="", code=0):
    return subprocess.CompletedProcess([], code, stdout, stderr)


class ProbeTests(unittest.TestCase):
    serial = "not-published-12345"

    def test_android_allowlist_and_redaction(self):
        values = {"ro.product.device": "shennong", "ro.product.model": "23116PN5BC",
                  "ro.boot.slot_suffix": "_b", "ro.build.version.incremental": self.serial,
                  "ro.build.fingerprint": "invalid\n" + self.serial}
        keys = {p[0] for p in probe.PROPS.values()}
        count = []

        def run(args):
            count.append(args)
            if args == ["adb", "devices"]:
                return response(f"List of devices attached\n{self.serial}\tdevice\n")
            self.assertEqual(args[:4], ["adb", "-s", self.serial, "shell"])
            if args[4] == "getprop":
                self.assertIn(args[5], keys | {"ro.product.device", "ro.product.model"})
                return response(values.get(args[5], ""))
            self.assertIn(tuple(args[4:]), {p[0] for p in probe.READS.values()})
            return response(stderr=self.serial, code=1)

        result = probe.collect_adb("adb", run)
        self.assertEqual(len(count), 3 + len(keys) + len(probe.READS))
        self.assertEqual(result["slot_suffix"], "_b")
        self.assertIsNone(result["build_fingerprint"])
        self.assertIsNone(result["build_incremental"])
        self.assertNotIn(self.serial, json.dumps(result))

    def test_bad_enumeration(self):
        for listing in ("", "private offline", "private unauthorized", "first device\nsecond device",
                        "--option device", "List of devices attached\nprivate device product:x"):
            with self.subTest(listing=listing), self.assertRaises(probe.Refusal):
                probe.single(response(listing), adb=True)

    def test_wrong_android(self):
        calls = []

        def run(args):
            calls.append(args)
            return response("serial device\n" if args[-1] == "devices" else "not-shennong")

        with self.assertRaisesRegex(probe.Refusal, "identity mismatch"):
            probe.collect_adb("adb", run)
        self.assertEqual(len(calls), 3)

    def test_fastboot_guards_before_geometry(self):
        for userspace, product, keys in (("yes", "shennong", ["is-userspace"]),
                                         (None, "shennong", ["is-userspace"]),
                                         ("no", "other", ["is-userspace", "product"])):
            seen = []

            def run(args):
                if args[-1] == "devices":
                    return response("serial fastboot\n")
                seen.append(args[-1])
                value = {"is-userspace": userspace, "product": product}[args[-1]]
                return response(stderr=f"{args[-1]}: {value}\n")

            with self.assertRaises(probe.Refusal):
                probe.collect_fastboot("fastboot", run)
            self.assertEqual(seen, keys)

    def test_fastboot_allowlist_ambiguous_and_missing(self):
        values = {"is-userspace": "no", "product": "shennong", "current-slot": "b",
                  "partition-size:boot_b": "0x4000000", "partition-size:userdata": "0x0"}

        def run(args):
            if args == ["fastboot", "devices"]:
                return response(f"{self.serial}\tfastboot\n")
            self.assertEqual(args[:4], ["fastboot", "-s", self.serial, "getvar"])
            key = args[-1]
            self.assertIn(key, set(values) | {"unlocked"} | {f"partition-size:{part}" for part in probe.PARTITIONS})
            if key == "unlocked":
                return response("unlocked: yes\n", "unlocked: no\n")
            if key not in values:
                return response(stderr=self.serial, code=1)
            return response(stderr=f"(bootloader) {key}: {values[key]}\nFinished.\n")

        result = probe.collect_fastboot("fastboot", run)
        self.assertEqual(result["current_slot"], "b")
        self.assertIsNone(result["unlocked"])
        self.assertEqual(result["partition_size_bytes"]["boot_b"], 0x4000000)
        self.assertIsNone(result["partition_size_bytes"]["userdata"])
        self.assertIsNone(result["partition_size_bytes"]["boot_a"])
        self.assertNotIn(self.serial, json.dumps(result))
