"""Reliability/resume regressions; all writes stay in synthetic temporary workspaces."""

from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_learning_system import LATER, ON, ROOT, build_synthetic_workspace, load_fixture, state


def snapshot(root):
    return {str(p.relative_to(root)): (str(p.readlink()) if p.is_symlink() else p.read_bytes())
            for p in root.rglob("*") if p.is_symlink() or p.is_file()}


class WorkspaceCase(unittest.TestCase):
    def setUp(self):
        self.current, self.reviews = load_fixture()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def workspace(self):
        build_synthetic_workspace(self.root, self.current, self.reviews)

    def save_state(self):
        for name, data in (("current", self.current), ("reviews", self.reviews)):
            (self.root / f"state/{name}.json").write_text(json.dumps(data), encoding="utf-8")

    def cli(self, *args):
        return subprocess.run([sys.executable, "-B", str(ROOT / "scripts/learning_state.py"),
                               "--root", str(self.root), *args], capture_output=True, text=True)


class ReliabilityTests(WorkspaceCase):
    def assert_error(self, current, reviews, path):
        before = deepcopy((current, reviews))
        errors = state.validate_data(current, reviews)
        self.assertTrue(any(e.startswith(path + ":") for e in errors), errors)
        self.assertEqual(errors, state.validate_data(current, reviews))
        self.assertEqual(before, (current, reviews))

    def test_bad_roots_return_paths(self):
        for bad in (None, [], "bad", 1, True):
            with self.subTest(bad=bad):
                self.assert_error(bad, self.reviews, "current")
                self.assert_error(self.current, bad, "reviews")

    def test_all_container_shapes_and_elements(self):
        paths = [("current", "courses"), ("current", "cadence"), ("current", "project_gates"),
                 ("current", "recent_logs"), ("reviews", "items"),
                 ("reviews", "items", 0, "deferrals"), ("reviews", "items", 0, "evidence_paths"),
                 ("reviews", "items", 0, "remaining_criteria"), ("reviews", "items", 0, "delegated_criteria")]
        paths += [("current", "courses", 0), ("current", "project_gates", 0),
                  ("current", "cadence", next(iter(self.current["cadence"]))), ("reviews", "items", 0),
                  ("reviews", "items", 0, "remaining_criteria", 0),
                  ("reviews", "items", 0, "deferrals", 0),
                  ("reviews", "items", 0, "delegated_criteria", 0)]
        for keys in paths:
            for bad in (None, "bad", 7, True, [], {}):
                with self.subTest(keys=keys, bad=bad):
                    data = {"current": deepcopy(self.current), "reviews": deepcopy(self.reviews)}
                    data["reviews"]["items"][0]["deferrals"] = [{}]
                    data["reviews"]["items"][0]["delegated_criteria"] = [{}]
                    node = data
                    for key in keys[:-1]:
                        node = node[key]
                    if isinstance(bad, type(node[keys[-1]])):
                        continue
                    node[keys[-1]] = bad
                    path = "".join(f"[{k}]" if isinstance(k, int) else ("." if i else "") + k for i, k in enumerate(keys))
                    self.assert_error(data["current"], data["reviews"], path)

    def test_bad_ids_fields_and_references_have_paths(self):
        cases = [("current", ("courses", 0, "course_id")), ("current", ("courses", 0, "next_action")),
                 ("current", ("courses", 0, "contract")), ("current", ("recent_logs", 0)),
                 ("reviews", ("items", 0, "review_id")), ("reviews", ("items", 0, "priority")),
                 ("reviews", ("items", 0, "carrier")), ("reviews", ("items", 0, "evidence_paths", 0)),
                 ("reviews", ("items", 0, "remaining_criteria", 0, "criterion_id"))]
        for source, keys in cases:
            with self.subTest(source=source, keys=keys):
                data = {"current": deepcopy(self.current), "reviews": deepcopy(self.reviews)}
                node = data[source]
                for key in keys[:-1]:
                    node = node[key]
                node[keys[-1]] = []
                path = source + "".join(f"[{k}]" if isinstance(k, int) else "." + k for k in keys)
                self.assert_error(data["current"], data["reviews"], path)

    def test_null_due_and_valid_first_due_do_not_compare(self):
        self.reviews["items"][0].update(due_on=None, first_due_on="2026-01-01")
        self.assert_error(self.current, self.reviews, "reviews.items[0].due_on")

    def test_invalid_timezone_is_a_validation_error(self):
        for zone in (None, [], "", "Invalid/Nowhere", "/etc/passwd", "../timezone"):
            with self.subTest(zone=zone):
                self.current["timezone"] = zone
                self.assert_error(self.current, self.reviews, "current.timezone")

    def test_required_consumer_fields_and_schema_cannot_be_omitted(self):
        for field in ("schema_version", "focus_course", "objective", "timezone", "view_date",
                      "last_learning_update", "cadence", "courses", "project_gates", "recent_logs",
                      "misconceptions_detail", "decisions"):
            c = deepcopy(self.current)
            del c[field]
            self.assert_error(c, self.reviews, f"current.{field}")
        for field in ("course_id", "role", "status", "current_unit", "mastery_summary", "next_action", "contract"):
            c = deepcopy(self.current)
            del c["courses"][0][field]
            self.assert_error(c, self.reviews, f"current.courses[0].{field}")
        for field in ("review_id", "course", "kind", "priority", "mode", "carrier", "lifecycle",
                      "due_on", "first_due_on", "defer_count", "last_evidence_on", "evidence_paths",
                      "remaining_criteria", "must_next_session", "target", "context"):
            r = deepcopy(self.reviews)
            del r["items"][0][field]
            self.assert_error(self.current, r, f"reviews.items[0].{field}")
        self.current["schema_version"] = True
        self.assert_error(self.current, self.reviews, "current.schema_version")

    def test_migration_snapshot_is_optional_and_validated_when_present(self):
        self.assertNotIn("migration_snapshot", self.current)
        self.assertEqual(state.validate_data(self.current, self.reviews), [])
        self.assertNotIn("迁移前原文", state.render(self.current, self.reviews))
        with_none = deepcopy(self.current)
        with_none["migration_snapshot"] = None
        self.assertEqual(state.validate_data(with_none, self.reviews), [])
        for bad in ("", 123, []):
            c = deepcopy(self.current)
            c["migration_snapshot"] = bad
            self.assert_error(c, self.reviews, "current.migration_snapshot")
        self.current["migration_snapshot"] = "learning-log/system/old-memory.md"
        self.workspace()
        self.assertEqual(state.check(self.root, self.current, self.reviews), [])
        self.assertIn("迁移前原文：`learning-log/system/old-memory.md`", state.render(self.current, self.reviews))
        (self.root / "learning-log/system/old-memory.md").unlink()
        self.assertTrue(any("old-memory.md" in e for e in state.check(self.root, self.current, self.reviews)))

    def test_zero_course_workspace_validates_renders_plans_resumes_and_checks(self):
        empty_current = {
            "schema_version": 1,
            "focus_course": None,
            "objective": "新建空白学习工作区",
            "timezone": "UTC",
            "view_date": ON,
            "last_learning_update": ON,
            "cadence": {},
            "courses": [],
            "project_gates": [],
            "recent_logs": [],
            "misconceptions_detail": "state/details/misconceptions.md",
            "decisions": "learning-log/system/decisions-archive.md",
        }
        empty_reviews = {"schema_version": 1, "items": []}
        self.assertEqual(state.validate_data(empty_current, empty_reviews), [])
        # focus_course=None is rejected when courses exist.
        bad = deepcopy(self.current)
        bad["focus_course"] = None
        self.assert_error(bad, self.reviews, "current.focus_course")
        # Plan, resume, render, check, and panel all succeed cleanly on 0 courses.
        p = state.plan(empty_current, empty_reviews, ON)
        self.assertIsNone(p["focus_course"])
        self.assertEqual(p["question_budget"], 0)
        res = state.resume(empty_current, empty_reviews, mode="new", on=ON, root=self.root)
        self.assertEqual(res["status"], "no-courses")
        self.assertIsNone(res["course_id"])
        build_synthetic_workspace(self.root, empty_current, empty_reviews)
        self.assertEqual(state.check(self.root, empty_current, empty_reviews), [])
        self.assertIn("尚未注册课程", (self.root / "MEMORY.md").read_text(encoding="utf-8"))
        panel_result = self.cli("panel", "--at", f"{ON}T12:00:00Z")
        self.assertEqual(panel_result.returncode, 0, panel_result.stdout + panel_result.stderr)
        facts = json.loads(panel_result.stdout)
        self.assertIsNone(facts["focus_course"])
        self.assertEqual(facts["courses"], [])
        self.assertEqual(facts["deadlines"], {"available": False, "configured": False})

    def test_counts_reject_negative_and_bool_but_allow_used_above_quota(self):
        cid = next(iter(self.current["cadence"]))
        for field in ("used", "quota"):
            for bad in (-1, True, 1.5, None):
                c = deepcopy(self.current)
                c["cadence"][cid][field] = bad
                self.assert_error(c, self.reviews, f"current.cadence.{cid}.{field}")
        for bad in (-1, True):
            r = deepcopy(self.reviews)
            r["items"][0]["defer_count"] = bad
            self.assert_error(self.current, r, "reviews.items[0].defer_count")
        self.current["cadence"][cid].update(used=100, quota=1)
        self.assertEqual(state.validate_data(self.current, self.reviews), [])

    def test_check_stops_after_structure_errors(self):
        self.assertEqual(state.check(self.root, [], self.reviews), ["current: expected object"])

    def assert_rejected_without_writes(self, expected):
        before = snapshot(self.root)
        for args in (("check",), ("render", "--write")):
            result = self.cli(*args)
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn(expected, result.stdout + result.stderr)
            self.assertNotIn("Traceback", result.stdout + result.stderr)
            self.assertEqual(snapshot(self.root), before)

    def test_invalid_json_and_structure_fail_before_writes(self):
        self.workspace()
        for content in ("{bad", "[]", '{"courses": null}'):
            (self.root / "state/current.json").write_text(content, encoding="utf-8")
            self.assert_rejected_without_writes("current")

    def test_bad_reference_missing_external_broken_and_loop_symlinks(self):
        self.workspace()
        p = self.root / "bad-reference"
        for target in ("missing", str(ROOT / "AGENTS.md"), "bad-reference"):
            with self.subTest(target=target):
                p.symlink_to(target)
                self.reviews["items"][0]["evidence_paths"] = ["bad-reference"]
                self.save_state()
                self.assert_rejected_without_writes("bad-reference")
                p.unlink()
        for ref in ("missing", "../outside.md", str(ROOT / "AGENTS.md")):
            self.reviews["items"][0]["evidence_paths"] = [ref]
            self.save_state()
            self.assert_rejected_without_writes(ref)

    def test_missing_registry_and_skill_links_fail_closed(self):
        self.workspace()
        for ref in ("curriculum/registry.md", ".claude/skills/learn/SKILL.md", ".agents/skills/learn",
                    "CLAUDE.md", ".agents/skills/review-queue"):
            p = self.root / ref
            saved = p.readlink() if p.is_symlink() else p.read_bytes()
            p.unlink()
            self.assert_rejected_without_writes(ref)
            if isinstance(saved, Path):
                p.symlink_to(saved)
            else:
                p.write_bytes(saved)

    def test_external_skill_and_memory_links_fail_closed(self):
        self.workspace()
        for ref in (".claude/skills/learn/SKILL.md", "MEMORY.md"):
            p = self.root / ref
            saved = p.read_bytes()
            p.unlink()
            p.symlink_to(ROOT / "AGENTS.md")
            self.assert_rejected_without_writes(ref)
            p.unlink()
            p.write_bytes(saved)

    def test_old_or_missing_view_can_be_repaired(self):
        self.workspace()
        for missing in (False, True):
            p = self.root / "MEMORY.md"
            if missing:
                p.unlink()
            else:
                p.write_text("outdated", encoding="utf-8")
            result = self.cli("check")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("MEMORY.md", result.stdout + result.stderr)
            before = (self.root / "state/reviews.json").read_bytes()
            result = self.cli("render", "--write", "--on", self.current["view_date"])
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(self.cli("check").returncode, 0)
            self.assertEqual(before, (self.root / "state/reviews.json").read_bytes())

    def test_size_failure_does_not_write(self):
        self.workspace()
        self.current["objective"] = "x" * 15001
        self.save_state()
        self.assert_rejected_without_writes("15 KB")

    def test_unique_temporary_file_preserves_existing_tmp_and_cleans_failure(self):
        p = self.root / "view.md"
        p.write_text("original", encoding="utf-8")
        old_tmp = self.root / "view.md.tmp"
        old_tmp.write_text("unrelated", encoding="utf-8")
        state.write_text(p, "new")
        self.assertEqual(old_tmp.read_text(encoding="utf-8"), "unrelated")
        before = snapshot(self.root)
        with patch.object(Path, "replace", side_effect=OSError("injected replace failure")):
            with self.assertRaises(OSError):
                state.write_text(p, "failed")
        self.assertEqual(snapshot(self.root), before)

    def test_optional_capability_track_fields_are_validated_and_rendered_generically(self):
        eng = next(c for c in self.current["courses"] if c["course_id"] == "engineering-workflow")
        index = self.current["courses"].index(eng)
        for field in ("baseline", "details", "consecutive_coding_sessions_without_evidence"):
            c = deepcopy(self.current)
            del c["courses"][index][field]
            self.assert_error(c, self.reviews, f"current.courses[{index}].{field}")
        for bad in (-1, True):
            c = deepcopy(self.current)
            c["courses"][index]["consecutive_coding_sessions_without_evidence"] = bad
            self.assert_error(c, self.reviews, f"current.courses[{index}].consecutive_coding_sessions_without_evidence")
        # Generalized: any custom course carrying TRACKING_FIELDS gets the same validation and rendering.
        custom = deepcopy(eng)
        custom["course_id"] = "custom-practice-track"
        custom["contract"] = "curriculum/custom-practice-track/COURSE.md"
        custom["details"] = "state/details/custom-practice-track.md"
        c_with_custom = deepcopy(self.current)
        c_with_custom["courses"].append(custom)
        self.assertEqual(state.validate_data(c_with_custom, self.reviews), [])
        self.assertIn("- Capability track (custom-practice-track):", state.render(c_with_custom, self.reviews))
        # Removing engineering-workflow leaves the workspace valid without the capability line.
        self.current["courses"].remove(eng)
        self.reviews["items"] = [r for r in self.reviews["items"] if r["course"] != "engineering-workflow"]
        self.assertEqual(state.validate_data(self.current, self.reviews), [])
        output = state.render(self.current, self.reviews)
        self.assertNotIn("- Capability track (engineering-workflow):", output)
        self.assertIn("Course Dashboard", output)
        self.assertIn("Review Queue", output)

    def test_render_lists_only_the_head_of_the_review_queue(self):
        opened = [r for r in self.reviews["items"] if r["lifecycle"] == "open"]
        self.assertGreater(len(opened), state.REVIEW_ROWS)
        output = state.render(self.current, self.reviews)
        table = output.split("## Review Queue", 1)[1].split("## Project Gates", 1)[0]
        rows = [line for line in table.splitlines() if line.startswith("| rv.")]
        self.assertEqual(len(rows), state.REVIEW_ROWS)
        self.assertIn(f"其余 {len(opened) - state.REVIEW_ROWS} 项未列出", table)
        self.assertIn(f"开放 {len(opened)} 项", table)
        self.assertIn(f" | {self.current['focus_course']} | ", rows[0])
        self.assertIn("到期问答按课：", table)

    def test_render_keeps_frozen_reviews_out_of_the_queue_table(self):
        opened = [r for r in self.reviews["items"] if r["lifecycle"] == "open"]
        frozen = [r for r in opened if r["course"] == "stanford-cs144"]
        self.assertNotIn("冻结", state.render(self.current, self.reviews))
        next(c for c in self.current["courses"] if c["course_id"] == "stanford-cs144")["status"] = "paused"
        table = state.render(self.current, self.reviews).split("## Review Queue", 1)[1].split("## Project Gates", 1)[0]
        self.assertIn(f"开放 {len(opened)} 项", table)
        self.assertIn(f"冻结 {len(frozen)} 项（课程暂停：stanford-cs144；", table)
        rows = [line for line in table.splitlines() if line.startswith("| rv.")]
        self.assertTrue(rows)
        self.assertFalse(any("| stanford-cs144 |" in row for row in rows), rows)

    def test_paused_courses_fold_into_one_line(self):
        next(c for c in self.current["courses"] if c["course_id"] == "stanford-cs144")["status"] = "paused"
        output = state.render(self.current, self.reviews)
        dashboard, rest = output.split("## Course Dashboard", 1)[1].split("## Evidence Routes", 1)
        self.assertNotIn("| stanford-cs144 |", dashboard)
        self.assertIn("| algorithms-princeton |", dashboard)
        self.assertIn("暂停：`stanford-cs144`。", dashboard)
        routes = rest.split("## Review Queue", 1)[0]
        self.assertNotIn("- stanford-cs144:", routes)
        self.assertIn("- algorithms-princeton:", routes)

    def test_summary_must_not_carry_the_generated_status_pointer(self):
        course = next(c for c in self.current["courses"] if "status_detail" in c)
        self.assertEqual(state.cap_errors(self.root, self.current), [])
        course["mastery_summary"] = "一句结论" + state.STATUS_POINTER.format(course["status_detail"])
        [error] = state.cap_errors(self.root, self.current)
        self.assertIn(".mastery_summary: contains the generated status pointer", error)
        self.assertIn(course["course_id"], error)

    def test_past_dates_ignore_exercise_numbers_and_recent_or_future_dates(self):
        on = "2026-04-15"
        self.assertEqual(state.past_dates("作业2（5.2.3–5.6.5）04-03 23:59；作业3（5-5至5-10）04-15截止", on), ["2026-04-03"])
        self.assertEqual(state.past_dates("HW2(04-14)、HW3(04-22)；ex10-5；测验2026-03-28", on), ["2026-03-28"])
        self.assertEqual(state.past_dates("在notes新建2026-01-08-数据结构笔记", on), [])
        self.assertEqual(state.past_dates("假期 01-05 复课", "2026-12-20"), [])
        self.assertEqual(state.past_dates("12-28 截止", "2027-01-05"), ["2026-12-28"])
        self.assertEqual(state.past_dates("02-30 不是日期", on), [])

    def test_render_lists_only_the_newest_logs(self):
        self.current["recent_logs"] = [f"learning-log/x/{i}.md" for i in range(state.LOG_ROWS + 3)]
        logs = state.render(self.current, self.reviews).split("## Recent Learning Logs", 1)[1].split("## Decisions")[0]
        self.assertIn("learning-log/x/0.md", logs)
        self.assertNotIn(f"learning-log/x/{state.LOG_ROWS}.md", logs)
        self.assertIn("更早 3 条", logs)

    def test_budget_error_names_overage_and_largest_cells(self):
        course = self.current["courses"][0]
        course["mastery_summary"] = "长" * 6000
        output = state.render(self.current, self.reviews)
        [error] = state.budget_errors(output, self.current)
        self.assertIn(f"{len(output.encode()) - state.BUDGET} over", error)
        self.assertIn(f"{course['course_id']}.mastery_summary 18000 B", error)
        self.assertEqual(state.budget_errors("x" * state.BUDGET, self.current), [])

    def test_cell_cap_names_overage_and_status_file(self):
        self.workspace()
        self.assertEqual(state.cap_errors(self.root, self.current), [])
        i, course = next((i, c) for i, c in enumerate(self.current["courses"]) if "status_detail" in c)
        course["mastery_summary"] = "长" * 101
        [error] = state.cap_errors(self.root, self.current)
        self.assertTrue(error.startswith(f"current.courses[{i}].mastery_summary: 303 B exceeds 300 B cap by 3"), error)
        self.assertIn(course["progress"], error)
        self.save_state()
        result = self.cli("render", "--write")
        self.assertEqual(result.returncode, 1)
        self.assertIn("exceeds 300 B cap", result.stdout)

    def test_archived_courses_skip_caps(self):
        self.workspace()
        course = self.current["courses"][0]
        course["status"], course["next_action"] = "archived", "长" * 200
        del course["status_detail"]
        self.assertEqual(state.cap_errors(self.root, self.current), [])

    def test_status_detail_required_with_current_coverage(self):
        self.workspace()
        i, course = next((i, c) for i, c in enumerate(self.current["courses"]) if "status_detail" in c)
        del course["status_detail"]
        self.assertEqual(state.cap_errors(self.root, self.current),
                         [f"current.courses[{i}].status_detail: required for courses with coverage_current ({course['course_id']})"])

    def test_progress_required_with_current_coverage(self):
        self.workspace()
        i, course = next((i, c) for i, c in enumerate(self.current["courses"]) if "progress" in c)
        del course["progress"]
        self.assertEqual(state.cap_errors(self.root, self.current),
                         [f"current.courses[{i}].progress: required for courses with coverage_current ({course['course_id']})"])

    def test_dashboard_row_points_to_status_file(self):
        course = next(c for c in self.current["courses"] if "status_detail" in c)
        row = next(l for l in state.render(self.current, self.reviews).splitlines() if l.startswith(f"| {course['course_id']} |"))
        self.assertIn(f"完整状态 `{course['status_detail']}`", row)


class ProgressTests(WorkspaceCase):
    def setUp(self):
        super().setUp()
        self.course = next(c for c in self.current["courses"] if "status_detail" in c)
        self.course["progress"] = f"state/progress/{self.course['course_id']}.json"
        self.workspace()
        m = self.module = Path(self.course["coverage_current"]).stem
        self.coverage = self.root / self.course["coverage_current"]
        self.coverage.write_text("| ID | 内容 | Requirement |\n|---|---|---|\n"
                                 f"| {m}.s00 | 封面 | context |\n| {m}.k01 | a | required |\n| {m}.k02 | b | required |\n",
                                 encoding="utf-8")
        self.progress = {"schema_version": 1, "course": self.course["course_id"],
                         "modules": {m: {"notes": ["模块备注"]}},
                         "items": {f"{m}.k01": {"state": "taught", "level": None, "updated_on": "2026-01-12",
                                                "note": "讲后应用正确", "evidence": [self.course["contract"]]},
                                   f"{m}.k02": {"state": "untaught", "level": None, "updated_on": None,
                                                "note": "未教", "evidence": []}}}
        self.write_progress()

    def write_progress(self):
        (self.root / self.course["progress"]).write_text(json.dumps(self.progress, ensure_ascii=False), encoding="utf-8")

    def test_valid_progress_generates_current_module_rows(self):
        self.assertEqual(state.progress_errors(self.root, self.current), [])
        page = state.render_status(self.course, self.progress, state.current_ids(self.root, self.course))
        self.assertIn(f"| {self.module}.k01 | 已教 | — | 讲后应用正确 |", page)
        self.assertIn("- 模块备注", page)

    def test_coverage_and_progress_ids_must_match(self):
        with self.coverage.open("a", encoding="utf-8") as stream:
            stream.write(f"| {self.module}.k03 | c | required |\n")
        self.progress["items"][f"{self.module}.k09"] = {"state": "untaught", "note": "x"}
        self.write_progress()
        errors = state.progress_errors(self.root, self.current)
        self.assertTrue(any(f"coverage item {self.module}.k03 has no progress entry" in e for e in errors), errors)
        self.assertTrue(any(f"progress item {self.module}.k09 is not in the coverage tables" in e for e in errors), errors)

    def test_item_fields_are_validated(self):
        k01 = self.progress["items"][f"{self.module}.k01"]
        k01["state"], k01["evidence"] = "verified", ["learning-log/missing.md"]
        self.write_progress()
        errors = state.progress_errors(self.root, self.current)
        self.assertTrue(any(e.endswith(".level: verified items need a level") for e in errors), errors)
        self.assertTrue(any("missing.md" in e for e in errors), errors)

    def test_position_marker_in_coverage_is_rejected(self):
        with self.coverage.open("a", encoding="utf-8") as stream:
            stream.write("- you_are_here: k01\n")
        self.assertTrue(any("personal position marker" in e for e in state.progress_errors(self.root, self.current)))

    def test_unrecorded_state_and_backticked_ids(self):
        with self.coverage.open("a", encoding="utf-8") as stream:
            stream.write(f"| `{self.module}.k03` | c | required |\n")
        self.progress["items"][f"{self.module}.k03"] = {"state": "unrecorded", "note": "待核对日志"}
        self.write_progress()
        self.assertEqual(state.progress_errors(self.root, self.current), [])
        page = state.render_status(self.course, self.progress, state.current_ids(self.root, self.course))
        self.assertIn(f"| {self.module}.k03 | 未核 | — | 待核对日志 |", page)

    def test_page_ranges_are_validated_and_counted(self):
        self.progress["modules"][self.module]["pages"] = {"deck.pdf": {"covered": "1-3,5", "not-started": "4"}}
        self.write_progress()
        self.assertEqual(state.progress_errors(self.root, self.current), [])
        page = state.render_status(self.course, self.progress, state.current_ids(self.root, self.course))
        self.assertIn("- 讲义 deck.pdf：covered 4 页，not-started 1 页", page)
        self.progress["modules"][self.module]["pages"]["deck.pdf"]["partial"] = "3"
        self.progress["modules"][self.module]["pages"]["other.pdf"] = {"covered": "2-x"}
        self.write_progress()
        errors = state.progress_errors(self.root, self.current)
        self.assertTrue(any("deck.pdf: page listed under two statuses" in e for e in errors), errors)
        self.assertTrue(any("other.pdf: expected" in e for e in errors), errors)

    def test_check_flags_stale_page_and_render_write_regenerates_it(self):
        result = self.cli("check")
        self.assertEqual(result.returncode, 1)
        self.assertIn(f"{self.course['status_detail']}: differs from", result.stdout)
        self.assertEqual(self.cli("render", "--write").returncode, 0)
        self.assertEqual((self.root / self.course["status_detail"]).read_text(encoding="utf-8"),
                         state.render_status(self.course, self.progress, state.current_ids(self.root, self.course)))
        self.assertEqual(self.cli("check").returncode, 0, self.cli("check").stdout)

    def test_item_writer_validates_before_writing_and_regenerates_the_status_page(self):
        cid, k01, k02 = self.course["course_id"], f"{self.module}.k01", f"{self.module}.k02"
        log = self.course["contract"]
        before = snapshot(self.root)
        for args, expected in (((k02, "--state", "verified", "--note", "通过"), "verified items need a level"),
                               ((k02, "--state", "taught", "--note", "长" * 100), "exceeds 240 B cap"),
                               ((f"{self.module}.k99", "--state", "taught", "--note", "x"), "is not in"),
                               ((k02, "--state", "taught", "--note", "x", "--evidence", "missing.md"), "missing.md")):
            with self.subTest(args=args):
                result = self.cli("item", cid, *args)
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn(expected, result.stdout + result.stderr)
                self.assertNotIn("Traceback", result.stdout + result.stderr)
                self.assertEqual(snapshot(self.root), before)
        result = self.cli("item", cid, k02, "--state", "taught", "--note", "讲后应用正确", "--evidence", log,
                          "--on", "2026-01-16")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        item = json.loads((self.root / self.course["progress"]).read_text(encoding="utf-8"))["items"][k02]
        self.assertEqual((item["state"], item["note"], item["updated_on"], item["evidence"]),
                         ("taught", "讲后应用正确", "2026-01-16", [log]))
        self.assertIn("讲后应用正确", (self.root / self.course["status_detail"]).read_text(encoding="utf-8"))
        self.assertEqual(self.cli("check").returncode, 0, self.cli("check").stdout)
        self.cli("item", cid, k01, "--state", "verified", "--level", "M3", "--note", "隔天复测通过")
        self.cli("item", cid, k01, "--state", "taught", "--note", "新情境失败")
        items = json.loads((self.root / self.course["progress"]).read_text(encoding="utf-8"))["items"]
        self.assertEqual((items[k01]["state"], items[k01]["level"]), ("taught", "M3"))
        self.cli("item", cid, k01, "--state", "taught", "--level", "none", "--note", "新情境失败")
        self.assertIsNone(json.loads((self.root / self.course["progress"]).read_text(encoding="utf-8"))["items"][k01]["level"])

    def test_advisories_report_drift_without_failing_check(self):
        for other in self.current["courses"]:
            if other is not self.course and "progress" in other:
                mod = Path(other["coverage_current"]).stem
                (self.root / other["coverage_current"]).write_text(f"| {mod}.k01 | x | required |\n", encoding="utf-8")
                state.write_json(self.root / other["progress"], {
                    "schema_version": 1, "course": other["course_id"],
                    "items": {f"{mod}.k01": {"state": "untaught", "level": None, "updated_on": None, "note": "未教", "evidence": []}},
                })
        on, item = "2026-11-17", f"{self.module}.k01"
        self.course["next_action"] = "fixture next action"
        self.assertEqual(state.advisories(self.root, self.current, on), [])
        self.course["next_action"] = "作业6 11-06 23:59 截止"
        self.progress["items"][item]["note"] = "新情境 M3 通过，待间隔复测"
        self.write_progress()
        date_note, level_note = state.advisories(self.root, self.current, on)
        self.assertIn("next_action: names past date(s) 2026-11-06", date_note)
        self.assertIn(f"{self.course['progress']}: 1 item(s) name a level", level_note)
        self.assertIn(item, level_note)
        self.progress["items"][item].update(state="verified", level="M3")
        self.write_progress()
        self.assertEqual(len(state.advisories(self.root, self.current, on)), 1)
        self.progress["items"][item].update(state="taught", level=None)
        self.write_progress()
        self.course["status"] = "paused"
        self.assertEqual(state.advisories(self.root, self.current, on), [])
        self.course["status"] = "active"
        self.save_state()
        self.assertEqual(self.cli("render", "--write").returncode, 0)
        result = self.cli("check")
        self.assertEqual(result.returncode, 0, result.stdout)
        report = json.loads(result.stdout)
        self.assertTrue(report["ok"])
        self.assertTrue(any(item in w for w in report["warnings"]), report)

    def test_progress_sync_adds_new_items_and_reports_orphans_without_deleting_evidence(self):
        cid = self.course["course_id"]
        # Append a new required item and a context row to the coverage table.
        with self.coverage.open("a", encoding="utf-8") as stream:
            stream.write(f"| {self.module}.k03 | c | required |\n| {self.module}.s99 | 备注 | context |\n")
        # Before sync, check fails because k03 is missing from progress.
        self.assertEqual(self.cli("check").returncode, 1)
        res = self.cli("progress-sync", cid, "--on", ON)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        payload = json.loads(res.stdout)
        self.assertEqual(payload["added"], [f"{self.module}.k03"])
        self.assertEqual(payload["orphaned"], [])
        saved = json.loads((self.root / self.course["progress"]).read_text(encoding="utf-8"))
        self.assertIn(f"{self.module}.k03", saved["items"])
        self.assertEqual(saved["items"][f"{self.module}.k03"]["state"], "untaught")
        self.assertNotIn(f"{self.module}.s99", saved["items"])
        self.assertEqual(saved["items"][f"{self.module}.k01"]["state"], "taught")
        self.assertIn(f"{self.module}.k03", (self.root / self.course["status_detail"]).read_text(encoding="utf-8"))
        self.assertEqual(self.cli("check").returncode, 0, self.cli("check").stdout)
        # If an existing item disappears from coverage, progress-sync reports it and never deletes evidence.
        self.coverage.write_text(
            "| ID | 内容 | Requirement |\n|---|---|---|\n"
            f"| {self.module}.k02 | b | required |\n| {self.module}.k03 | c | required |\n",
            encoding="utf-8",
        )
        before = snapshot(self.root)
        orphan_res = self.cli("progress-sync", cid)
        self.assertNotEqual(orphan_res.returncode, 0)
        orphan_payload = json.loads(orphan_res.stdout)
        self.assertEqual(orphan_payload["orphaned"], [f"{self.module}.k01"])
        self.assertEqual(snapshot(self.root), before)
        still_there = json.loads((self.root / self.course["progress"]).read_text(encoding="utf-8"))
        self.assertIn(f"{self.module}.k01", still_there["items"])


class WriterTests(WorkspaceCase):
    def setUp(self):
        super().setUp()
        self.workspace()
        self.log = "learning-log/demo/2026-01-15-session.md"
        (self.root / self.log).parent.mkdir(parents=True, exist_ok=True)
        (self.root / self.log).write_text("log\n", encoding="utf-8")

    def ok(self, *args):
        result = self.cli(*args)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def rejected(self, expected, *args):
        before = snapshot(self.root)
        result = self.cli(*args)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(expected, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stdout + result.stderr)
        self.assertEqual(snapshot(self.root), before)

    def saved(self):
        return tuple(json.loads((self.root / f"state/{name}.json").read_text(encoding="utf-8")) for name in ("current", "reviews"))

    def review(self, review_id):
        return next(r for r in self.saved()[1]["items"] if r["review_id"] == review_id)

    def journal(self, ref):
        path = self.root / ref
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []

    def assert_checks(self):
        result = self.cli("check")
        self.assertEqual(result.returncode, 0, result.stdout)

    def pause(self, course_id):
        current = self.saved()[0]
        next(c for c in current["courses"] if c["course_id"] == course_id)["status"] = "paused"
        (self.root / "state/current.json").write_text(json.dumps(current), encoding="utf-8")

    def new_review(self, review_id):
        return self.ok("review-add", review_id, "--course", "algorithms-princeton", "--target", "新目标",
                       "--kind", "repair", "--priority", "high", "--due", "2026-01-16",
                       "--criterion", "a=换情境说明甲", "--evidence", self.log, "--context", "讲后应用错一处",
                       "--on", ON)

    def test_course_rewrites_cells_and_focus_and_republishes(self):
        self.ok("course", "stanford-cs144", "--next", "新的下一步", "--focus")
        current = self.saved()[0]
        course = next(c for c in current["courses"] if c["course_id"] == "stanford-cs144")
        self.assertEqual((course["next_action"], current["focus_course"]), ("新的下一步", "stanford-cs144"))
        self.assertIn("新的下一步", (self.root / "MEMORY.md").read_text(encoding="utf-8"))
        self.assert_checks()
        self.rejected("exceeds 240 B cap", "course", "stanford-cs144", "--next", "长" * 100)
        self.rejected("give --unit", "course", "stanford-cs144")
        self.ok("objective", "本周目标")
        self.assertEqual(self.saved()[0]["objective"], "本周目标")
        self.pause("algorithms-princeton")
        self.rejected("is paused", "course", "algorithms-princeton", "--focus")

    def test_review_add_merge_defer_and_settle_follow_the_cycle_rules(self):
        self.new_review("rv.demo.alg.new")
        review = self.review("rv.demo.alg.new")
        self.assertEqual({k: review[k] for k in ("lifecycle", "due_on", "first_due_on", "defer_count", "deferrals",
                                                  "next_criterion_id", "last_evidence_on")},
                         {"lifecycle": "open", "due_on": "2026-01-16", "first_due_on": "2026-01-16", "defer_count": 0,
                          "deferrals": [], "next_criterion_id": "a", "last_evidence_on": ON})
        self.ok("review-add", "rv.demo.alg.new", "--merge", "--course", "algorithms-princeton", "--criterion", "b=乙",
                "--due", ON, "--evidence", self.log, "--context", "补一条", "--on", ON)
        review = self.review("rv.demo.alg.new")
        self.assertEqual([c["criterion_id"] for c in review["remaining_criteria"]], ["a", "b"])
        self.assertEqual((review["due_on"], review["first_due_on"]), (ON, ON))
        self.rejected("already open", "review-add", "rv.demo.alg.new", "--merge", "--course", "algorithms-princeton",
                      "--criterion", "b=重复", "--evidence", self.log, "--context", "x")
        self.ok("review-defer", "rv.demo.alg.new", "--to", "2026-01-18", "--reason", "截止优先", "--evidence", self.log,
                "--on", ON)
        review = self.review("rv.demo.alg.new")
        self.assertEqual((review["due_on"], review["first_due_on"], review["defer_count"]), ("2026-01-18", ON, 1))
        self.assertEqual(review["deferrals"][-1], {"recorded_on": ON, "previous_due_on": ON,
                                                   "due_on": "2026-01-18", "reason": "截止优先", "evidence_path": self.log})
        self.rejected("later than", "review-defer", "rv.demo.alg.new", "--to", "2026-01-17", "--reason", "x",
                      "--evidence", self.log, "--on", ON)
        attempt = ("--condition", "cold", "--support", "none", "--evidence", self.log, "--on", "2026-01-18")
        self.rejected("give --next-due", "review-settle", "rv.demo.alg.new", "a", "--result", "correct", "--close", *attempt)
        self.ok("review-settle", "rv.demo.alg.new", "a", "--result", "correct", "--close", "--next-due", "2026-01-21", *attempt)
        review = self.review("rv.demo.alg.new")
        self.assertEqual({k: review[k] for k in ("due_on", "first_due_on", "defer_count", "deferrals",
                                                  "next_criterion_id", "last_evidence_on")},
                         {"due_on": "2026-01-21", "first_due_on": "2026-01-21", "defer_count": 0, "deferrals": [],
                          "next_criterion_id": "b", "last_evidence_on": "2026-01-18"})
        self.ok("review-settle", "rv.demo.alg.new", "b", "--result", "correct", "--close", *attempt)
        review = self.review("rv.demo.alg.new")
        self.assertEqual((review["lifecycle"], review["remaining_criteria"], review["next_criterion_id"]),
                         ("completed", [], None))
        self.rejected("is not open", "review-settle", "rv.demo.alg.new", "b", "--result", "correct", "--close", *attempt)
        self.assertEqual([(a["target"], a["condition"], a["result"]) for a in self.journal(state.ATTEMPTS)],
                         [("rv.demo.alg.new/a", "cold", "correct"), ("rv.demo.alg.new/b", "cold", "correct")])
        self.assertEqual(self.saved()[0]["last_learning_update"], "2026-01-18")
        self.assert_checks()

    def test_review_add_merge_escalates_priority_and_kind(self):
        self.ok("review-add", "rv.demo.alg.low", "--course", "algorithms-princeton", "--target", "t", "--kind", "retention",
                "--priority", "normal", "--due", "2026-01-16", "--criterion", "x=甲", "--evidence", self.log,
                "--context", "初始", "--on", ON)
        self.ok("review-add", "rv.demo.alg.low", "--merge", "--course", "algorithms-princeton", "--kind", "repair",
                "--priority", "high", "--criterion", "y=乙", "--evidence", self.log, "--context", "升级",
                "--on", ON)
        escalated = self.review("rv.demo.alg.low")
        self.assertEqual((escalated["kind"], escalated["priority"]), ("repair", "high"))
        self.ok("review-add", "rv.demo.alg.low", "--merge", "--course", "algorithms-princeton", "--kind", "retention",
                "--priority", "low", "--criterion", "z=丙", "--evidence", self.log, "--context", "不降级",
                "--on", ON)
        kept = self.review("rv.demo.alg.low")
        self.assertEqual((kept["kind"], kept["priority"]), ("repair", "high"))
        self.assert_checks()

    def test_review_add_caps_open_reviews_per_course(self):
        count = sum(r["course"] == "algorithms-princeton" and r["lifecycle"] == "open" for r in self.saved()[1]["items"])
        for i in range(count, state.REVIEW_CAP):
            self.new_review(f"rv.demo.alg.fill{i}")
        self.rejected(f"cap {state.REVIEW_CAP}", "review-add", "rv.demo.alg.over", "--course", "algorithms-princeton",
                      "--target", "t", "--kind", "repair", "--priority", "high", "--due", "2026-01-16",
                      "--criterion", "a=x", "--evidence", self.log, "--context", "x", "--on", ON)

    def test_paused_course_reviews_stay_frozen(self):
        review = next(r for r in self.saved()[1]["items"] if r["course"] == "stanford-cs144" and r["lifecycle"] == "open")
        self.pause("stanford-cs144")
        criterion = review["remaining_criteria"][0]["criterion_id"]
        self.rejected("frozen", "review-settle", review["review_id"], criterion, "--condition", "cold", "--support", "none",
                      "--result", "correct", "--close", "--evidence", self.log)
        self.rejected("frozen", "review-defer", review["review_id"], "--to", "2030-01-01", "--reason", "x",
                      "--evidence", self.log)
        self.rejected("frozen", "review-add", "rv.cs.x", "--course", "stanford-cs144", "--target", "t", "--kind", "repair",
                      "--priority", "high", "--due", "2030-01-01", "--criterion", "a=x", "--evidence", self.log,
                      "--context", "x")

    def test_attempts_validate_targets_and_feed_metrics(self):
        def record(target, condition, support, result, *extra):
            self.ok("attempt", "engineering-workflow", target, "--condition", condition, "--support", support,
                    "--result", result, "--evidence", self.log, "--on", ON, *extra)

        record("t1", "cold", "none", "correct")
        record("t1", "cold", "light", "correct")
        record("t2", "cold", "none", "wrong")
        record("t2", "cold", "none", "wrong")
        record("t3", "after-teaching", "none", "slip", "--flagged", "2", "--self-found", "1")
        attempts = self.ok("metrics")["journal"]["attempts"]
        self.assertEqual(attempts["by_condition"]["cold"],
                         {"n": 4, "correct_unaided": 1, "correct_with_support": 1, "slip": 0, "wrong": 2})
        self.assertEqual((attempts["total"], attempts["cold_unaided_pass_rate"], attempts["slip_share"],
                          attempts["self_found_rate"], attempts["repeated_cold_failures"]),
                         (5, 0.25, 0.2, 0.5, {"t2": 2}))
        self.assertEqual(self.ok("metrics", "--course", "stanford-cs144")["journal"]["attempts"]["total"], 0)
        self.assertEqual(self.ok("metrics", "--since", "2026-01-16")["journal"]["attempts"]["total"], 0)
        self.assertEqual(self.saved()[0]["last_learning_update"], ON)
        common = ("--condition", "cold", "--support", "none", "--result", "correct", "--evidence", self.log)
        self.rejected("no review rv.none", "attempt", "stanford-cs144", "rv.none/x", *common)
        self.rejected("not an item of", "attempt", "stanford-cs144", "cs144.c0.k99", *common)
        self.rejected("go together", "attempt", "engineering-workflow", "t4", *common, "--flagged", "1")
        self.rejected("log: learning-log/none.md", "attempt", "engineering-workflow", "t4", "--condition", "cold",
                      "--support", "none", "--result", "correct", "--evidence", "learning-log/none.md")
        self.assert_checks()

    def test_sessions_record_tiers_minutes_and_recent_logs_including_z_suffix(self):
        sid = self.ok("session", "start", "--course", "algorithms-princeton", "--tier", "standard",
                      "--at", f"{ON}T14:00:00Z")["session_id"]
        self.assertEqual(sid, f"{ON}-1")
        self.ok("session", "tier", sid, "light", "--at", f"{ON}T14:40+00:00")
        self.ok("session", "end", sid, "--log", self.log, "--at", f"{ON}T15:00:00Z")
        self.assertEqual(self.saved()[0]["recent_logs"][0], self.log)
        self.assertEqual(self.ok("metrics")["journal"]["sessions"],
                         {"ended": 1, "open": [], "minutes_by_tier": {"standard": 40, "light": 20},
                          "minutes_by_course": {"algorithms-princeton": 60}})
        self.rejected("already ended", "session", "end", sid, "--log", self.log)
        self.rejected("unknown session", "session", "tier", f"{ON}-9", "deep")
        second = self.ok("session", "start", "--course", "algorithms-princeton", "--tier", "deep",
                         "--at", f"{ON}T16:00+00:00")["session_id"]
        self.assertEqual(second, f"{ON}-2")
        self.rejected("earlier than", "session", "end", second, "--log", self.log, "--at", f"{ON}T15:59+00:00")
        self.assertEqual(self.ok("metrics")["journal"]["sessions"]["open"], [second])
        # A deep practice session records kind and does not override lecture/homework last_tier on the panel.
        lecture = self.ok("session", "start", "--course", "stanford-cs144", "--tier", "standard", "--kind", "lecture",
                          "--at", f"{ON}T17:00+00:00")["session_id"]
        self.ok("session", "end", lecture, "--log", self.log, "--at", f"{ON}T17:30+00:00")
        practice = self.ok("session", "start", "--course", "stanford-cs144", "--tier", "deep", "--kind", "practice",
                           "--at", f"{ON}T18:00+00:00")["session_id"]
        self.ok("session", "end", practice, "--log", self.log, "--at", f"{ON}T18:30+00:00")
        self.assertEqual(self.ok("panel", "--at", f"{ON}T19:00+00:00")["last_tier"]["stanford-cs144"], "standard")
        self.assert_checks()
        self.pause("stanford-cs144")
        self.rejected("is paused", "session", "start", "--course", "stanford-cs144", "--tier", "standard")

    def test_check_reports_broken_journal_lines(self):
        (self.root / state.ATTEMPTS).write_text('{"on": "bad"}\nnot json\n[]\n', encoding="utf-8")
        (self.root / state.SESSIONS).write_text(
            f'{{"event":"start","session_id":"{ON}-1","course":"algorithms-princeton","tier":"standard","kind":"bogus","at":"{ON}T10:00+00:00"}}\n',
            encoding="utf-8",
        )
        result = self.cli("check")
        self.assertEqual(result.returncode, 1, result.stdout)
        for expected in ("state/attempts.jsonl:1.on", "state/attempts.jsonl:2:", "state/attempts.jsonl:3: expected object",
                         "state/sessions.jsonl:1.kind"):
            self.assertIn(expected, result.stdout)

    def test_plan_course_option_reads_that_course_without_writing(self):
        before = snapshot(self.root)
        p = self.ok("plan", "--course", "stanford-cs144", "--on", ON)
        self.assertEqual(p["focus_course"], "stanford-cs144")
        self.assertEqual({r["course"] for r in p["selected_questions"]}, {"stanford-cs144"})
        self.assertEqual(snapshot(self.root), before)
        self.rejected("unknown course", "plan", "--course", "no-such-course")

    def test_panel_reports_facts_without_writing_and_handles_deadlines_states(self):
        before = snapshot(self.root)
        facts = self.ok("panel", "--at", f"{ON}T12:00:00Z")
        self.assertEqual(facts["deadlines"], {"available": False, "configured": False})
        self.assertEqual(facts["queue"]["open"], sum(r["lifecycle"] == "open" for r in self.reviews["items"]))
        self.assertEqual(facts["due_by_course"], state.plan(self.current, self.reviews, ON)["due_by_course"])
        self.assertEqual(snapshot(self.root), before)
        course = facts["courses"][0]["course_id"]
        self.assertEqual(facts["prepared"], {})
        prep = self.root / state.PREP_DIR / course
        prep.mkdir(parents=True)
        (prep / "opening.html").write_text("<p>旧开场题</p>", encoding="utf-8")
        (prep / "prereq.html").write_text("<!-- 主题：测试 -->\n<p>前置串讲</p>", encoding="utf-8")
        (prep / "pack.md").write_text("基于：learning-log/demo/x.md，k03\n讲解要点\n", encoding="utf-8")
        prepared = self.ok("panel", "--at", f"{ON}T12:00:00Z")["prepared"]
        self.assertEqual(set(prepared), {course})
        self.assertEqual(set(prepared[course]), {"prereq", "pack", "pack_basis"})
        self.assertEqual(prepared[course]["pack_basis"], "基于：learning-log/demo/x.md，k03")
        # Broken materials/deadlines.json sets configured=True, available=False.
        snapshot_file = self.root / state.DEADLINE_SNAPSHOT
        snapshot_file.parent.mkdir(parents=True, exist_ok=True)
        snapshot_file.write_text("{broken", encoding="utf-8")
        broken = self.ok("panel", "--at", f"{ON}T12:00:00Z")["deadlines"]
        self.assertFalse(broken["available"])
        self.assertTrue(broken["configured"])
        self.assertIn("reason", broken)
        # Valid source-agnostic materials/deadlines.json with Z timestamps and source metadata.
        owed = [{"course": "a", "name": name, "due_at": due, "lock_at": None}
                for name, due in (("旧", "2026-01-10T23:59:00Z"), ("近", "2026-01-16T23:59:00Z"),
                                  ("远", "2026-02-20T23:59:00Z"))]
        snapshot_file.write_text(json.dumps({
            "schema": 1,
            "source": "manual",
            "checked_at": f"{ON}T08:00:00Z",
            "owed": owed,
            "courses": {"a": {"status": "ok"}, "b": {"status": "error"}},
        }), encoding="utf-8")
        deadlines = self.ok("panel", "--at", f"{ON}T12:00:00Z")["deadlines"]
        self.assertTrue(deadlines["available"])
        self.assertTrue(deadlines["configured"])
        self.assertEqual(deadlines["source"], "manual")
        self.assertEqual((deadlines["overdue"], [d["name"] for d in deadlines["upcoming"]], deadlines["failed_courses"]),
                         (1, ["近"], ["b"]))

    def test_panel_text_format_renders_numbered_choices_and_hides_unconfigured_deadlines(self):
        before = snapshot(self.root)
        res = self.cli("panel", "--at", f"{ON}T12:00:00Z", "--format", "text")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("1. 轻（低注意力）", res.stdout)
        self.assertIn("2. 常（中等注意力） [默认]", res.stdout)
        self.assertIn("algorithms-princeton", res.stdout)
        self.assertIn("待做题", res.stdout)
        self.assertNotIn("开场题", res.stdout)
        self.assertNotIn("【近期截止】", res.stdout)
        self.assertEqual(snapshot(self.root), before)
        prep = self.root / state.PREP_DIR / "algorithms-princeton"
        prep.mkdir(parents=True)
        (prep / "prereq.html").write_text("<p>前置串讲</p>", encoding="utf-8")
        res_prep = self.cli("panel", "--at", f"{ON}T12:00:00Z", "--format", "text")
        self.assertEqual(res_prep.returncode, 0, res_prep.stdout + res_prep.stderr)
        self.assertIn("有前置串讲", res_prep.stdout)
        # Once materials/deadlines.json exists, text mode renders the deadlines block.
        snap = self.root / state.DEADLINE_SNAPSHOT
        snap.parent.mkdir(parents=True, exist_ok=True)
        snap.write_text(json.dumps({
            "schema_version": 1,
            "source": "manual",
            "checked_at": f"{ON}T08:00:00Z",
            "owed": [{"course": "linear-algebra", "name": "HW1", "due_at": "2026-01-16T23:59:00Z", "lock_at": None}],
        }), encoding="utf-8")
        res2 = self.cli("panel", "--at", f"{ON}T12:00:00Z", "--format", "text")
        self.assertEqual(res2.returncode, 0, res2.stdout + res2.stderr)
        self.assertIn("【近期截止】", res2.stdout)
        self.assertIn("[linear-algebra] HW1", res2.stdout)
        # Prompt example reflects current focus_course or <课程 ID> placeholder when no focus exists.
        self.assertIn("例：“2，algorithms-princeton”", res2.stdout)
        self.assertIn("例：“2，stanford-cs144”",
                      state.format_panel_text({**state.panel(self.root, self.current, self.reviews, state.parse_iso_datetime(f"{ON}T12:00:00Z")),
                                               "focus_course": "stanford-cs144"}))
        self.assertIn("例：“2，<课程 ID>”",
                      state.format_panel_text({"as_of": f"{ON}T12:00+00:00", "focus_course": None,
                                               "deadlines": {"available": False, "configured": False},
                                               "courses": [], "queue": {"open": 0, "overdue": 0, "frozen": 0}}))

    def test_panel_render_html_start_and_close_escapes_script_close_and_rejects_escape(self):
        # Start panel rendered to output/start-panel.html with custom tasks and </script> payload.
        extra = json.dumps({"tasks": {"standard": ["防注入 </script> 测试"]}, "default_tier": "deep"}, ensure_ascii=False)
        res = self.cli("panel", "--at", f"{ON}T12:00:00Z", "--render-html", "start",
                       "--extra-json", extra, "--out", "output/start-panel.html")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        out_path = self.root / "output/start-panel.html"
        self.assertTrue(out_path.is_file())
        html = out_path.read_text(encoding="utf-8")
        self.assertNotIn("/*DATA*/null", html)
        self.assertIn(r"防注入 <\/script> 测试", html)
        self.assertNotIn("防注入 </script> 测试", html)
        # Close panel rendered to stdout cleanly.
        close_extra = json.dumps({"candidates": [{"course": "Algorithms", "course_id": "algorithms-princeton",
                                                  "label": "路径压缩", "kind": "lecture"}]}, ensure_ascii=False)
        res_close = self.cli("panel", "--at", f"{ON}T12:00:00Z", "--render-html", "close", "--extra-json", close_extra)
        self.assertEqual(res_close.returncode, 0, res_close.stdout + res_close.stderr)
        self.assertIn("路径压缩", res_close.stdout)
        self.assertNotIn("/*DATA*/null", res_close.stdout)
        # Path escape and invalid JSON are rejected without Traceback.
        for bad_args in (
            ("panel", "--render-html", "start", "--out", "../escape.html"),
            ("panel", "--render-html", "start", "--extra-json", "{bad"),
            ("panel", "--out", "output/x.html"),
        ):
            bad = self.cli(*bad_args)
            self.assertNotEqual(bad.returncode, 0, bad_args)
            self.assertNotIn("Traceback", bad.stdout + bad.stderr)


class ResumeTests(WorkspaceCase):
    def invoke(self, *args):
        output = io.StringIO()
        with redirect_stdout(output):
            code = state.main(["--root", str(self.root), "resume", *args])
        self.assertEqual(code, 0, output.getvalue())
        return json.loads(output.getvalue())

    def test_course_mainline_and_read_only_modes(self):
        self.current["objective"] = "tooling side activity"
        self.workspace()
        before = snapshot(self.root)
        for mode in ("continuing", "maintenance"):
            for day in (ON, LATER):
                for course in self.current["courses"][:2]:
                    with patch.object(state, "plan", side_effect=AssertionError("must not plan")):
                        result = self.invoke("--mode", mode, "--course", course["course_id"], "--on", day)
                    self.assertEqual(result["current_unit"], course["current_unit"])
                    self.assertEqual(result["next_action"], course["next_action"])
                    self.assertEqual(result["materials"]["contract"], course["contract"])
                    self.assertEqual(result["materials"]["status_detail"], course["status_detail"])
                    self.assertNotIn("question_budget", result)
                    self.assertNotIn("review_plan", result)
        with patch.object(state, "plan", side_effect=AssertionError("must not plan")):
            result = self.invoke()
        self.assertEqual(result["course_id"], self.current["focus_course"])
        self.assertEqual(result["mode"], "continuing")
        self.assertEqual(snapshot(self.root), before)

    def test_new_selects_only_the_chosen_course_without_changing_focus(self):
        self.workspace()
        before = snapshot(self.root)
        result = self.invoke("--mode", "new", "--course", "stanford-cs144", "--on", ON)
        plan = result["review_plan"]
        self.assertEqual({r["course"] for r in plan["selected_questions"] + plan["remaining_due_questions"]},
                         {"stanford-cs144"})
        self.assertEqual(plan["focus_course"], "stanford-cs144")
        self.assertIn("algorithms-princeton", plan["due_by_course"])
        self.assertEqual(snapshot(self.root), before)

    def test_paused_course_reports_its_frozen_reviews_and_stays_out_of_new_plans(self):
        next(c for c in self.current["courses"] if c["course_id"] == "stanford-cs144")["status"] = "paused"
        self.workspace()
        before = snapshot(self.root)
        frozen = {r["review_id"] for r in self.reviews["items"]
                  if r["lifecycle"] == "open" and r["course"] == "stanford-cs144"}
        result = self.invoke("--mode", "maintenance", "--course", "stanford-cs144")
        self.assertEqual(set(result["paused"]["frozen_review_ids"]), frozen)
        self.assertEqual(result["current_unit"], self.current["courses"][1]["current_unit"])
        other = self.invoke("--mode", "new", "--course", "algorithms-princeton", "--on", ON)
        self.assertNotIn("paused", other)
        plan = other["review_plan"]
        self.assertEqual(plan["counts"]["frozen"], len(frozen))
        self.assertEqual({r["course"] for r in plan["selected_questions"]}, {"algorithms-princeton"})
        self.assertEqual(snapshot(self.root), before)

    def test_resume_points_to_the_deadline_view_only_when_it_is_a_workspace_file(self):
        self.workspace()
        self.assertNotIn("deadlines", self.invoke())
        view = self.root / state.DEADLINES_VIEW
        view.parent.mkdir(parents=True, exist_ok=True)
        view.write_text("# 作业截止\n", encoding="utf-8")
        before = snapshot(self.root)
        for mode in ("continuing", "new"):
            self.assertEqual(self.invoke("--mode", mode, "--on", ON)["deadlines"]["view"], state.DEADLINES_VIEW)
        self.assertNotIn("deadlines", self.invoke("--mode", "maintenance"))
        self.assertEqual(snapshot(self.root), before)
        with tempfile.TemporaryDirectory() as other:
            outside = Path(other) / "DEADLINES.md"
            outside.write_text("outside\n", encoding="utf-8")
            view.unlink()
            view.symlink_to(outside)
            self.assertNotIn("deadlines", self.invoke())

    def test_resume_module_does_not_mutate_inputs(self):
        self.workspace()
        before = deepcopy((self.current, self.reviews))
        for mode in ("new", "continuing", "maintenance"):
            state.resume(self.current, self.reviews, course="stanford-cs144", mode=mode, root=self.root)
            self.assertEqual(before, (self.current, self.reviews))

    def test_unknown_course_fails(self):
        self.workspace()
        before = snapshot(self.root)
        result = self.cli("resume", "--course", "unknown-course")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown-course", result.stdout + result.stderr)
        self.assertEqual(snapshot(self.root), before)

    def test_tooling_bypasses_global_load_and_accepts_actual_contract(self):
        p = self.root / "curriculum/obsidian/COURSE.md"
        p.parent.mkdir(parents=True)
        p.write_bytes((ROOT / "curriculum/examples/obsidian/COURSE.md").read_bytes())
        for corrupt in (False, True):
            if corrupt:
                (self.root / "state").mkdir()
                (self.root / "state/current.json").write_text("{bad", encoding="utf-8")
                (self.root / "state/reviews.json").write_text("[]", encoding="utf-8")
            before = snapshot(self.root)
            with patch.object(state, "load", side_effect=AssertionError("must not load global state")), \
                    patch.object(state, "plan", side_effect=AssertionError("must not plan")):
                result = self.invoke("--mode", "tooling", "--course", "obsidian")
            self.assertEqual(result["materials"]["contract"], "curriculum/obsidian/COURSE.md")
            self.assertEqual(snapshot(self.root), before)

    def test_tooling_rejects_non_tooling_traversal_and_external_symlink(self):
        p = self.root / "curriculum/ordinary/COURSE.md"
        p.parent.mkdir(parents=True)
        p.write_text("- Scheduling role: `primary`\n", encoding="utf-8")
        outside = self.root / "curriculum/external"
        outside.symlink_to(ROOT / "curriculum/examples/obsidian", target_is_directory=True)
        before = snapshot(self.root)
        for course in ("ordinary", "../obsidian", "/tmp/obsidian", "external", "", "a/b", "a\\b"):
            result = self.cli("resume", "--mode", "tooling", "--course", course)
            self.assertNotEqual(result.returncode, 0, course)
            self.assertNotIn("Traceback", result.stdout + result.stderr)
        self.assertNotEqual(self.cli("resume", "--mode", "tooling").returncode, 0)
        self.assertEqual(snapshot(self.root), before)

    def test_normal_modes_route_tooling_without_planning(self):
        self.workspace()
        before = snapshot(self.root)
        for mode in ("new", "continuing"):
            with patch.object(state, "plan", side_effect=AssertionError("must not plan")):
                result = self.invoke("--mode", mode, "--course", "obsidian")
            self.assertIn("--mode tooling --course obsidian", result["route"])
            self.assertNotIn("review_plan", result)
        self.assertEqual(snapshot(self.root), before)

    def test_all_read_only_commands_leave_disk_unchanged(self):
        self.workspace()
        before = snapshot(self.root)
        for args in (("plan", "--on", ON), ("render",), ("check",), ("metrics",),
                     ("review", self.reviews["items"][0]["review_id"]), ("resume",),
                     ("resume", "--mode", "maintenance"), ("resume", "--mode", "new")):
            result = self.cli(*args)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(snapshot(self.root), before)


class HostCounterexampleTests(WorkspaceCase):
    def test_resume_rejects_bad_selected_materials_without_planning_or_writes(self):
        self.workspace()
        course = next(c for c in self.current["courses"] if c["course_id"] == self.current["focus_course"])
        link = self.root / "bad-link"
        link.symlink_to(ROOT / "AGENTS.md")
        broken = self.root / "broken-link"
        broken.symlink_to("missing")
        loop = self.root / "loop-link"
        loop.symlink_to("loop-link")
        for field in state.COURSE_REFS:
            for ref in ("../outside.md", "/etc/passwd", "curriculum/missing/COURSE.md",
                        "bad-link", "broken-link", "loop-link"):
                with self.subTest(field=field, ref=ref):
                    original = deepcopy(course)
                    course[field] = ref
                    self.save_state()
                    before = snapshot(self.root)
                    for mode in ("continuing", "maintenance"):
                        with redirect_stdout(io.StringIO()), patch.object(state, "plan", side_effect=AssertionError("must not plan")), \
                                patch.object(state, "check", side_effect=AssertionError("must not check")), \
                                patch.object(state, "render", side_effect=AssertionError("must not render")):
                            with self.assertRaisesRegex(ValueError, "outside|passwd|missing|link"):
                                state.main(["--root", str(self.root), "resume", "--mode", mode])
                        self.assertEqual(snapshot(self.root), before)
                    course.clear()
                    course.update(original)

    def test_resume_cli_rejects_host_material_counterexamples(self):
        self.workspace()
        course = next(c for c in self.current["courses"] if c["course_id"] == self.current["focus_course"])
        for ref in ("../outside.md", "/etc/passwd", "curriculum/missing/COURSE.md"):
            course["contract"] = ref
            self.save_state()
            before = snapshot(self.root)
            result = self.cli("resume")
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn(ref, result.stderr + result.stdout)
            self.assertNotIn("Traceback", result.stderr + result.stdout)
            self.assertEqual(snapshot(self.root), before)

    def test_resume_only_checks_selected_materials_without_reading_contents(self):
        self.workspace()
        chosen = self.current["courses"][0]
        other = self.current["courses"][1]
        (self.root / other["contract"]).unlink()
        other["evidence"] = "missing-unrelated-evidence.md"
        self.save_state()
        allowed_reads = {(self.root / "state/current.json").resolve(), (self.root / "state/reviews.json").resolve()}
        read_text = Path.read_text

        def read_only_state(path, *args, **kwargs):
            self.assertIn(path, allowed_reads)
            return read_text(path, *args, **kwargs)

        before = snapshot(self.root)
        with patch.object(Path, "read_text", read_only_state), \
                patch.object(state, "workspace_file", wraps=state.workspace_file) as resolve, \
                patch.object(state, "plan", side_effect=AssertionError("must not plan")), redirect_stdout(io.StringIO()):
            self.assertEqual(state.main(["--root", str(self.root), "resume", "--course", chosen["course_id"]]), 0)
        self.assertEqual([call.args[1] for call in resolve.call_args_list],
                         ["state/current.json", "state/reviews.json"] + [chosen[k] for k in state.COURSE_REFS if k in chosen]
                         + [state.DEADLINES_VIEW])
        self.assertEqual(snapshot(self.root), before)

    def test_unsafe_course_ids_are_field_errors(self):
        index = next(i for i, c in enumerate(self.current["courses"]) if c["role"] == "tooling")
        for unsafe in ("obsidian; echo NOT_EXECUTED", "../obsidian", "has space", "bad\nname"):
            self.current["courses"][index]["course_id"] = unsafe
            errors = state.validate_data(self.current, self.reviews)
            self.assertTrue(any(e.startswith(f"current.courses[{index}].course_id:") for e in errors), errors)
        self.current["courses"][index]["course_id"] = "valid_id-1"
        self.assertEqual(state.validate_data(self.current, self.reviews), [])

    def test_direct_resume_rejects_unsafe_ids_before_generating_route(self):
        unsafe = "obsidian; echo NOT_EXECUTED"
        c = next(c for c in self.current["courses"] if c["role"] == "tooling")
        c["course_id"] = unsafe
        self.current["focus_course"] = unsafe
        before = deepcopy((self.current, self.reviews))
        for course in (None, unsafe, [], 123):
            with self.assertRaisesRegex(ValueError, "resume.course"):
                state.resume(self.current, self.reviews, course=course)
        self.assertEqual(before, (self.current, self.reviews))

    def test_surrogate_text_is_rejected_at_its_field_and_check_returns_errors(self):
        paths = [("current", "objective"), ("current", "courses", 0, "next_action"),
                 ("reviews", "items", 0, "remaining_criteria", 0, "target"),
                 ("reviews", "items", 0, "target"), ("current", "courses", 0, "contract")]
        for keys in paths:
            data = {"current": deepcopy(self.current), "reviews": deepcopy(self.reviews)}
            node = data
            for key in keys[:-1]:
                node = node[key]
            node[keys[-1]] = "broken-" + chr(0xD800)
            path = "".join(f"[{k}]" if isinstance(k, int) else ("." if i else "") + k for i, k in enumerate(keys))
            errors = state.validate_data(data["current"], data["reviews"])
            self.assertTrue(any(e.startswith(path + ":") and "UTF-8" in e for e in errors), errors)
            self.assertEqual(state.check(self.root, data["current"], data["reviews"]), errors)
            json.dumps(errors, ensure_ascii=False).encode("utf-8")

    def test_surrogate_in_error_path_is_safe_to_serialize_and_print(self):
        self.workspace()
        key = "bad-" + chr(0xD800)
        self.current["cadence"][key] = {"quota": 1, "used": 0}
        self.save_state()
        before = snapshot(self.root)
        errors = state.validate_data(self.current, self.reviews)
        self.assertTrue(any(e.startswith("current.cadence.bad-\\ud800:") for e in errors), ascii(errors))
        json.dumps(errors, ensure_ascii=False).encode("utf-8")
        result = self.cli("check")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Traceback", result.stderr + result.stdout)
        self.assertEqual(snapshot(self.root), before)


class InitTests(WorkspaceCase):
    def copy_template(self):
        for rel in ("system", ".claude", ".agents", "curriculum/templates", "curriculum/examples"):
            shutil.copytree(ROOT / rel, self.root / rel, symlinks=True)
        shutil.copy2(ROOT / "AGENTS.md", self.root / "AGENTS.md")
        (self.root / "CLAUDE.md").symlink_to("AGENTS.md")

    def test_detect_timezone_precedence_and_utc_fallback(self):
        tz, src, warn = state.detect_timezone("America/New_York")
        self.assertEqual((tz, src, warn), ("America/New_York", "flag", None))
        with self.assertRaisesRegex(ValueError, "invalid IANA timezone"):
            state.detect_timezone("Invalid/Zone")
        with patch.dict(os.environ, {"TZ": ":Asia/Tokyo"}, clear=False):
            tz, src, warn = state.detect_timezone()
            self.assertEqual((tz, src, warn), ("Asia/Tokyo", "env:TZ", None))
        tz_file = self.root / "etc_timezone"
        tz_file.write_text("Europe/Berlin\n", encoding="utf-8")
        missing_lt = self.root / "no_localtime"
        with patch.dict(os.environ, {"TZ": ""}, clear=False):
            tz, src, warn = state.detect_timezone(localtime_path=missing_lt, timezone_file=tz_file)
            self.assertEqual((tz, src, warn), ("Europe/Berlin", "/etc/timezone", None))
            tz, src, warn = state.detect_timezone(localtime_path=missing_lt, timezone_file=self.root / "no_tz")
            self.assertEqual((tz, src), ("UTC", "fallback"))
            self.assertIsNotNone(warn)

    def test_uninitialized_workspace_shows_clear_init_guidance(self):
        self.copy_template()
        before = snapshot(self.root)
        for args in (("check",), ("resume",), ("panel",)):
            result = self.cli(*args)
            self.assertNotEqual(result.returncode, 0, args)
            output = result.stdout + result.stderr
            self.assertIn("learning_state.py init", output)
            self.assertNotIn("Traceback", output)
        self.assertEqual(snapshot(self.root), before)

    def test_init_zero_course_and_refuses_overwrite_without_force(self):
        self.copy_template()
        result = self.cli("init", "--timezone", "UTC", "--on", ON)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["courses"], [])
        self.assertIsNone(payload["focus_course"])
        self.assertTrue((self.root / "config/preferences.md").is_file())
        self.assertTrue((self.root / "curriculum/registry.md").is_file())
        self.assertTrue((self.root / "MEMORY.md").is_file())
        self.assertEqual(self.cli("check").returncode, 0, self.cli("check").stdout)
        before = snapshot(self.root)
        again = self.cli("init", "--timezone", "Asia/Tokyo")
        self.assertNotEqual(again.returncode, 0)
        self.assertIn("--force", again.stdout + again.stderr)
        self.assertNotIn("Traceback", again.stdout + again.stderr)
        self.assertEqual(snapshot(self.root), before)
        forced = self.cli("init", "--timezone", "Asia/Tokyo", "--force", "--on", ON)
        self.assertEqual(forced.returncode, 0, forced.stdout + forced.stderr)
        self.assertEqual(json.loads((self.root / "state/current.json").read_text(encoding="utf-8"))["timezone"], "Asia/Tokyo")
        self.assertEqual(self.cli("check").returncode, 0, self.cli("check").stdout)

    def test_init_with_example_courses_copies_initializes_progress_and_passes_check(self):
        self.copy_template()
        examples_before = snapshot(self.root / "curriculum/examples")
        result = self.cli(
            "init", "--timezone", "UTC", "--on", ON,
            "--course", "algorithms-princeton",
            "--course", "stanford-cs144",
            "--course", "engineering-workflow",
            "--course", "obsidian",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(
            payload["courses"],
            ["algorithms-princeton", "stanford-cs144", "engineering-workflow", "obsidian"],
        )
        self.assertEqual(payload["focus_course"], "algorithms-princeton")
        self.assertEqual(snapshot(self.root / "curriculum/examples"), examples_before)
        self.assertEqual(self.cli("check").returncode, 0, self.cli("check").stdout)
        alg_prog = json.loads((self.root / "state/progress/algorithms-princeton.json").read_text(encoding="utf-8"))
        self.assertGreater(len(alg_prog["items"]), 100)
        self.assertTrue(all(v["state"] == "untaught" for v in alg_prog["items"].values()))
        # Unknown example course fails cleanly before creating state.
        fresh = tempfile.TemporaryDirectory()
        self.addCleanup(fresh.cleanup)
        bad = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts/learning_state.py"),
             "--root", fresh.name, "init", "--timezone", "UTC", "--course", "no-such-example"],
            capture_output=True, text=True,
        )
        self.assertNotEqual(bad.returncode, 0)
        self.assertFalse((Path(fresh.name) / "state/current.json").exists())

    def test_init_demo_creates_full_sandbox_and_passes_all_commands(self):
        self.copy_template()
        result = self.cli("init", "--demo", "--timezone", "UTC", "--on", ON)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["demo"])
        self.assertEqual(payload["focus_course"], "algorithms-princeton")
        self.assertGreater(payload["reviews"], 10)
        for args in (("check",), ("resume", "--mode", "new", "--on", ON), ("plan", "--on", ON),
                     ("panel", "--at", f"{ON}T12:00:00Z"), ("metrics",)):
            res = self.cli(*args)
            self.assertEqual(res.returncode, 0, f"{args}: {res.stdout} {res.stderr}")
        bad = self.cli("init", "--demo", "--course", "obsidian")
        self.assertNotEqual(bad.returncode, 0)

    def test_init_demo_always_refuses_when_state_exists_even_with_force(self):
        self.copy_template()
        self.assertEqual(self.cli("init", "--timezone", "UTC", "--on", ON).returncode, 0)
        before = snapshot(self.root)
        for args in (("init", "--demo"), ("init", "--demo", "--force")):
            res = self.cli(*args)
            self.assertNotEqual(res.returncode, 0, args)
            output = res.stdout + res.stderr
            self.assertIn("refusing init --demo", output)
            self.assertNotIn("Traceback", output)
            self.assertEqual(snapshot(self.root), before)

    def test_course_add_scaffold_from_example_and_lifecycle_transitions(self):
        self.copy_template()
        self.assertEqual(self.cli("init", "--timezone", "UTC", "--on", ON).returncode, 0)
        # Add own course via --scaffold on a zero-course workspace -> auto-focuses it.
        added = self.cli("course-add", "linear-algebra", "--role", "primary", "--status", "onboarding",
                         "--title", "Linear Algebra", "--scaffold", "--on", ON)
        self.assertEqual(added.returncode, 0, added.stdout + added.stderr)
        payload = json.loads(added.stdout)
        self.assertEqual((payload["course"], payload["focus_course"]), ("linear-algebra", "linear-algebra"))
        self.assertTrue((self.root / "curriculum/linear-algebra/COURSE.md").is_file())
        self.assertTrue((self.root / "curriculum/linear-algebra/sources.json").is_file())
        contract_text = (self.root / "curriculum/linear-algebra/COURSE.md").read_text(encoding="utf-8")
        self.assertIn("- Course ID: `linear-algebra`", contract_text)
        self.assertIn("- Scheduling role: `primary`", contract_text)
        self.assertIn("- Contract state: onboarding", contract_text)
        self.assertIn("- Local materials: `materials/linear-algebra/`", contract_text)
        registry_text = (self.root / "curriculum/registry.md").read_text(encoding="utf-8")
        reg_row = next(line for line in registry_text.splitlines() if "`linear-algebra`" in line)
        self.assertNotIn("##", reg_row)
        self.assertIn("| `materials/linear-algebra/` | `onboarding` |", reg_row)
        self.assertEqual(self.cli("check").returncode, 0, self.cli("check").stdout)
        # Add an example course and a custom capability track with baseline.
        obs = self.cli("course-add", "obsidian", "--role", "tooling", "--from-example", "obsidian", "--on", ON)
        self.assertEqual(obs.returncode, 0, obs.stdout + obs.stderr)
        eng = self.cli("course-add", "my-practice", "--role", "independent", "--scaffold", "--with-baseline", "--on", ON)
        self.assertEqual(eng.returncode, 0, eng.stdout + eng.stderr)
        self.assertIn("- Capability track (my-practice):", (self.root / "MEMORY.md").read_text(encoding="utf-8"))
        self.assertEqual(self.cli("check").returncode, 0, self.cli("check").stdout)
        # Reject duplicate course_id and second primary without touching disk.
        before = snapshot(self.root)
        for bad_args in (
            ("course-add", "linear-algebra", "--role", "semester", "--scaffold"),
            ("course-add", "another-primary", "--role", "primary", "--scaffold"),
            ("course-add", "templates", "--role", "semester", "--scaffold"),
        ):
            res = self.cli(*bad_args)
            self.assertNotEqual(res.returncode, 0, bad_args)
            self.assertEqual(snapshot(self.root), before)
        # Pause -> resume with --focus -> change role & archive lifecycle.
        self.assertEqual(self.cli("course", "linear-algebra", "--status", "paused").returncode, 0)
        self.assertIn("暂停：`linear-algebra`。", (self.root / "MEMORY.md").read_text(encoding="utf-8"))
        self.assertNotEqual(self.cli("course", "linear-algebra", "--focus").returncode, 0)
        resumed = self.cli("course", "linear-algebra", "--status", "active", "--focus")
        self.assertEqual(resumed.returncode, 0, resumed.stdout + resumed.stderr)
        archived = self.cli("course", "linear-algebra", "--role", "semester", "--status", "archived")
        self.assertEqual(archived.returncode, 0, archived.stdout + archived.stderr)
        cur = json.loads((self.root / "state/current.json").read_text(encoding="utf-8"))
        self.assertNotIn("linear-algebra", cur["cadence"])
        self.assertEqual(self.cli("check").returncode, 0, self.cli("check").stdout)

    def test_course_status_syncs_to_registry_and_check_warns_on_drift(self):
        self.copy_template()
        self.assertEqual(self.cli("init", "--timezone", "UTC", "--on", ON).returncode, 0)
        res = self.cli("course-add", "stanford-cs144", "--role", "primary",
                       "--from-example", "stanford-cs144", "--on", ON)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        reg = self.root / "curriculum/registry.md"
        self.assertEqual(state._parse_registry_statuses(reg.read_text(encoding="utf-8"))["stanford-cs144"], "active")
        # Pausing updates both state/current.json and curriculum/registry.md with zero check warnings.
        self.assertEqual(self.cli("course", "stanford-cs144", "--status", "paused").returncode, 0)
        self.assertEqual(state._parse_registry_statuses(reg.read_text(encoding="utf-8"))["stanford-cs144"], "paused")
        report = json.loads(self.cli("check").stdout)
        self.assertTrue(report["ok"])
        self.assertEqual(report["warnings"], [])
        # Resuming updates registry back to active cleanly.
        self.assertEqual(self.cli("course", "stanford-cs144", "--status", "active", "--focus").returncode, 0)
        self.assertEqual(state._parse_registry_statuses(reg.read_text(encoding="utf-8"))["stanford-cs144"], "active")
        report = json.loads(self.cli("check").stdout)
        self.assertTrue(report["ok"])
        self.assertEqual(report["warnings"], [])
        # Manual drift in registry.md is surfaced as a check warning without failing check.
        reg.write_text(reg.read_text(encoding="utf-8").replace("| `active` |", "| `paused` |", 1), encoding="utf-8")
        drift_check = self.cli("check")
        self.assertEqual(drift_check.returncode, 0, drift_check.stdout)
        drift_report = json.loads(drift_check.stdout)
        self.assertTrue(any("curriculum/registry.md: stanford-cs144 status is paused" in w
                            for w in drift_report["warnings"]), drift_report)

    def test_parse_contract_meta_empty_local_materials_does_not_bleed_next_line(self):
        title, role, materials = state._parse_contract_meta(
            "# Demo Course\n\n- Scheduling role: `primary`\n- Local materials:\n\n## Official Sources\n",
            "demo",
        )
        self.assertEqual((title, role, materials), ("Demo Course", "primary", "—"))

    def test_course_add_scaffold_tooling_passes_tooling_resume(self):
        self.copy_template()
        self.assertEqual(self.cli("init", "--timezone", "UTC", "--on", ON).returncode, 0)
        res = self.cli("course-add", "notes-tool", "--role", "tooling", "--title", "Notes Tool", "--scaffold", "--on", ON)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        contract = (self.root / "curriculum/notes-tool/COURSE.md").read_text(encoding="utf-8")
        self.assertIn("- Course ID: `notes-tool`", contract)
        self.assertIn("- Scheduling role: `tooling`", contract)
        self.assertIn("- Contract state: ready", contract)
        tr = self.cli("resume", "--mode", "tooling", "--course", "notes-tool")
        self.assertEqual(tr.returncode, 0, tr.stdout + tr.stderr)
        self.assertEqual(json.loads(tr.stdout)["course_id"], "notes-tool")
        self.assertEqual(self.cli("check").returncode, 0, self.cli("check").stdout)

    def test_course_add_is_atomic_on_cap_budget_preflight_and_coverage_errors(self):
        self.copy_template()
        self.assertEqual(self.cli("init", "--timezone", "UTC", "--on", ON).returncode, 0)
        # 1. Over-cap summary/unit/next (--scaffold and --from-example) must roll back disk and registry.md.
        before = snapshot(self.root)
        for bad_flag, bad_val in (
            ("--summary", "x" * (state.CELL_CAPS["mastery_summary"] + 5)),
            ("--unit", "u" * (state.CELL_CAPS["current_unit"] + 5)),
            ("--next", "n" * (state.CELL_CAPS["next_action"] + 5)),
        ):
            res = self.cli("course-add", "over-cap", "--role", "semester", "--scaffold", bad_flag, bad_val, "--on", ON)
            self.assertNotEqual(res.returncode, 0, bad_flag)
            self.assertIn("errors", json.loads(res.stdout))
            self.assertEqual(snapshot(self.root), before, f"left disk dirty after {bad_flag}")
        ex_res = self.cli(
            "course-add", "cs144-copy", "--role", "semester", "--from-example", "stanford-cs144",
            "--summary", "x" * (state.CELL_CAPS["mastery_summary"] + 5), "--on", ON,
        )
        self.assertNotEqual(ex_res.returncode, 0)
        self.assertIn("errors", json.loads(ex_res.stdout))
        self.assertEqual(snapshot(self.root), before)
        # 2. Pre-existing coverage with you_are_here rolls back newly created log/progress/registry entries.
        cov_dir = self.root / "curriculum/bad-cov/coverage"
        cov_dir.mkdir(parents=True, exist_ok=True)
        (self.root / "curriculum/bad-cov/COURSE.md").write_text(
            "# Bad Cov\n\n- Course ID: `bad-cov`\n- Scheduling role: `semester`\n", encoding="utf-8"
        )
        (cov_dir / "index.md").write_text("# Index\n", encoding="utf-8")
        (cov_dir / "m1.md").write_text("| `bad-cov.m1.c1` | core | you_are_here |\n", encoding="utf-8")
        before_cov = snapshot(self.root)
        cov_res = self.cli("course-add", "bad-cov", "--role", "semester", "--on", ON)
        self.assertNotEqual(cov_res.returncode, 0)
        self.assertIn("personal position marker", cov_res.stdout)
        self.assertEqual(snapshot(self.root), before_cov)
        # 3. Broken existing workspace (missing evidence file of existing course) rejects new course cleanly.
        self.assertEqual(self.cli("course-add", "base-course", "--role", "primary", "--scaffold", "--on", ON).returncode, 0)
        (self.root / "learning-log/base-course/evidence.md").unlink()
        before_broken = snapshot(self.root)
        broken_res = self.cli("course-add", "second-course", "--role", "semester", "--scaffold", "--on", ON)
        self.assertNotEqual(broken_res.returncode, 0)
        self.assertIn("errors", json.loads(broken_res.stdout))
        self.assertEqual(snapshot(self.root), before_broken)
        # Restore evidence and verify MEMORY.md 15 KB budget rejection is also atomic.
        (self.root / "learning-log/base-course/evidence.md").write_text("# base-course Evidence Index\n\n", encoding="utf-8")
        cur_path = self.root / "state/current.json"
        cur = json.loads(cur_path.read_text(encoding="utf-8"))
        cur["objective"] = "o" * (state.BUDGET - 400)
        cur_path.write_text(json.dumps(cur, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        before_budget = snapshot(self.root)
        budget_res = self.cli("course-add", "over-budget", "--role", "semester", "--scaffold", "--on", ON)
        self.assertNotEqual(budget_res.returncode, 0)
        self.assertIn("15 KB", budget_res.stdout)
        self.assertEqual(snapshot(self.root), before_budget)

    def test_check_warns_when_coverage_course_parses_zero_progress_items(self):
        self.copy_template()
        self.assertEqual(self.cli("init", "--timezone", "UTC", "--on", ON).returncode, 0)
        cov_dir = self.root / "curriculum/rust-async/coverage"
        cov_dir.mkdir(parents=True, exist_ok=True)
        (self.root / "curriculum/rust-async/COURSE.md").write_text(
            "# Rust Async\n\n- Course ID: `rust-async`\n- Scheduling role: `primary`\n", encoding="utf-8"
        )
        (cov_dir / "index.md").write_text("# Index\n", encoding="utf-8")
        # Malformed IDs without dotted segments produce 0 parsed progress items.
        (cov_dir / "m01.md").write_text("| `m01-k1` | Future trait | required |\n", encoding="utf-8")
        added = self.cli("course-add", "rust-async", "--role", "primary", "--scaffold", "--on", ON)
        self.assertEqual(added.returncode, 0, added.stdout + added.stderr)
        prog = json.loads((self.root / "state/progress/rust-async.json").read_text(encoding="utf-8"))
        self.assertEqual(prog["items"], {})
        checked = self.cli("check")
        self.assertEqual(checked.returncode, 0, checked.stdout)
        report = json.loads(checked.stdout)
        self.assertTrue(report["ok"])
        self.assertTrue(
            any("0 tracked items" in w and "<prefix>.<module>.<item>" in w and "cs144.c0.s00" in w
                for w in report["warnings"]),
            report,
        )
        # Fixing column 1 to a dotted short-prefix ID and running progress-sync clears the warning.
        (cov_dir / "m01.md").write_text("| `ra.m01.k01` | Future trait | required |\n", encoding="utf-8")
        synced = self.cli("progress-sync", "rust-async")
        self.assertEqual(synced.returncode, 0, synced.stdout + synced.stderr)
        report2 = json.loads(self.cli("check").stdout)
        self.assertTrue(report2["ok"])
        self.assertEqual(report2["warnings"], [])


if __name__ == "__main__":
    unittest.main()
