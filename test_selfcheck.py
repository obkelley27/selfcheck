"""Tests for selfcheck.py, on throw-away folders:  python3 test_selfcheck.py"""
import json, os, shutil, subprocess, sys, tempfile, time, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "selfcheck.py")


class Tests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="selfcheck-test-")

    def tearDown(self):
        shutil.rmtree(self.d)

    def put(self, name, text):
        with open(os.path.join(self.d, name), "w") as f:
            f.write(text)

    def run_tool(self, *more, cmd="run"):
        r = subprocess.run([sys.executable, TOOL, cmd, self.d] + list(more), capture_output=True, text=True, timeout=60)
        return r.returncode, r.stdout + r.stderr

    def test_pass_fail_skip(self):
        self.put("check_good.py", "print('all fine')")
        self.put("check_bad.sh", "echo first; echo the door is open; exit 1")
        self.put("check_later.sh", "echo no key yet; exit 77")
        self.put("helper.py", "raise SystemExit(1)")
        code, out = self.run_tool()
        self.assertEqual(code, 1)
        self.assertIn("1 passed, 1 failed, 1 skipped", out)
        self.assertIn("the door is open", out)

    def test_new_then_since_then_fixed(self):
        self.put("check_door.sh", "exit 1")
        self.assertIn("(NEW)", self.run_tool()[1])
        self.assertIn("(failing since ", self.run_tool()[1])
        self.put("check_door.sh", "echo closed")
        code, out = self.run_tool()
        self.assertEqual(code, 0)
        self.assertIn("(fixed)", out)
        self.assertNotIn("(fixed)", self.run_tool()[1])
        self.assertEqual(len(self.run_tool(cmd="history")[1].splitlines()), 4)

    def test_hanging_check_is_stopped_with_its_children(self):
        mark = os.path.join(self.d, "still-alive")
        self.put("check_hang.sh", "(sleep 3; touch '%s') & sleep 30" % mark)
        began = time.time()
        code, out = self.run_tool("--timeout", "1")
        self.assertEqual(code, 1)
        self.assertIn("no answer after 1 seconds", out)
        self.assertLess(time.time() - began, 10)
        time.sleep(3)
        self.assertFalse(os.path.exists(mark))

    def test_no_checks_is_not_green(self):
        self.assertEqual(self.run_tool()[0], 1)

    def test_removed_check_is_noticed(self):
        self.put("check_a.sh", "exit 0")
        self.put("check_b.sh", "exit 0")
        self.run_tool()
        os.remove(os.path.join(self.d, "check_b.sh"))
        self.assertIn("GONE since the last run (nobody checks this now): b", self.run_tool()[1])

    def test_part_run_is_not_history(self):
        self.put("check_a.sh", "exit 0")
        self.put("check_b.sh", "exit 0")
        self.assertIn("1 passed", self.run_tool("--only", "a")[1])
        self.assertFalse(os.path.exists(os.path.join(self.d, "history.jsonl")))

    def test_broken_history_line(self):
        self.put("check_a.sh", "exit 0")
        self.put("history.jsonl", '{"when": "2030-01-01 03:00", "pas')
        self.assertEqual(self.run_tool()[0], 0)

    def test_at_the_same_time(self):
        for i in range(4):
            self.put("check_%d.sh" % i, "sleep 1")
        began = time.time()
        self.run_tool("--jobs", "4")
        self.assertLess(time.time() - began, 3)

    def test_examples(self):
        r = subprocess.run([sys.executable, TOOL, "run", os.path.join(HERE, "examples"), "--history", os.path.join(self.d, "h.jsonl")],
                           capture_output=True, text=True, timeout=60, env={k: v for k, v in os.environ.items() if k != "SELFCHECK_URL"})
        self.assertIn("1 skipped", r.stdout)
        self.assertEqual(len(json.loads(open(os.path.join(self.d, "h.jsonl")).read())["skipped"]), 1)


if __name__ == "__main__":
    unittest.main(warnings="ignore")
