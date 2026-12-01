import json
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().with_name("重启iPad.command")


class RestartScriptTests(unittest.TestCase):
    def run_script(self, devices, stdin_text="\n", restart_rc=0):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "uvx.log"
            # Export a bash function named `uvx` so bash invokes our stub instead of any real
            # binary even if the script resets PATH; no USB or iPad is ever touched.
            wrapper = (
                f'STUB_LOG={str(log)!r}\n'
                f'STUB_DEVICES={json.dumps(devices)!r}\n'
                f'STUB_RESTART_RC={restart_rc}\n'
                'uvx() {\n'
                '  printf "%s\\n" "$*" >> "$STUB_LOG"\n'
                '  case "$*" in\n'
                '    *"usbmux list"*) printf "%s\\n" "$STUB_DEVICES"; return 0 ;;\n'
                '    *"diagnostics restart"*) return "$STUB_RESTART_RC" ;;\n'
                '    *) return 99 ;;\n'
                '  esac\n'
                '}\n'
                'export -f uvx\n'
                'export STUB_LOG STUB_DEVICES STUB_RESTART_RC\n'
                f'/bin/bash {str(SCRIPT)!r}\n'
            )
            proc = subprocess.run(["/bin/bash", "-c", wrapper], input=stdin_text,
                                  capture_output=True, text=True, timeout=15)
            calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
            return proc, calls

    def test_zero_devices_reports_missing_and_exits_1(self):
        proc, calls = self.run_script([], stdin_text="\n")
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertNotIn("mapfile", proc.stderr)
        self.assertIn("没有找到 USB 连接的设备", proc.stdout)
        self.assertFalse(any("diagnostics restart" in c for c in calls))

    def test_multiple_devices_refuses_and_lists_udids(self):
        proc, calls = self.run_script(["UDID-1", "UDID-2"], stdin_text="\n")
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertIn("检测到多个设备：UDID-1 UDID-2", proc.stdout)
        self.assertFalse(any("diagnostics restart" in c for c in calls))

    def test_single_device_cancel_exits_0_without_restart(self):
        proc, calls = self.run_script(["UDID-1"], stdin_text="n\n")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("已取消", proc.stdout)
        self.assertFalse(any("diagnostics restart" in c for c in calls))

    def test_single_device_confirm_passes_udid_and_reports_success(self):
        proc, calls = self.run_script(["UDID-1"], stdin_text="y\n\n", restart_rc=0)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("iPad 已重启", proc.stdout)
        restart_calls = [c for c in calls if "diagnostics restart" in c]
        self.assertEqual(len(restart_calls), 1)
        self.assertIn("--udid UDID-1", restart_calls[0])
        self.assertIn("--reconnect", restart_calls[0])

    def test_restart_failure_is_not_masked_as_success(self):
        proc, _ = self.run_script(["UDID-1"], stdin_text="y\n\n", restart_rc=1)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertNotIn("iPad 已重启", proc.stdout)
        self.assertIn("失败", proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
