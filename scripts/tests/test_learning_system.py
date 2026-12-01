"""Regression checks use isolated synthetic copies; no live learning state is mutated."""

from copy import deepcopy
import hashlib
import importlib.util
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "scripts/fixtures/demo"
spec = importlib.util.spec_from_file_location("learning_state", ROOT / "scripts/learning_state.py")
state = importlib.util.module_from_spec(spec)
spec.loader.exec_module(state)

ON = "2026-01-15"
LATER = "2026-01-25"

SLIDE_DECKS = (
    ("00Intro", 4),
    ("15UnionFind", 10),
    ("14AnalysisOfAlgorithms", 4),
    ("13StacksAndQueues", 4),
    ("21ElementarySorts", 4),
    ("22Mergesort", 4),
    ("23Quicksort", 4),
    ("24PriorityQueues", 4),
    ("31ElementarySymbolTables", 4),
    ("32BinarySearchTrees", 4),
    ("33BalancedSearchTrees", 4),
    ("99GeometricSearch", 4),
    ("34HashTables", 4),
    ("35SearchingApplications", 4),
    ("41UndirectedGraphs", 4),
    ("42DirectedGraphs", 4),
    ("43MinimumSpanningTrees", 4),
    ("44ShortestPaths", 4),
    ("64MaxFlow", 4),
    ("51StringSorts", 4),
    ("52Tries", 4),
    ("53SubstringSearch", 4),
    ("54RegularExpressions", 4),
    ("55DataCompression", 4),
    ("65Reductions", 56),
    ("99LinearProgramming", 4),
)


def load_fixture():
    return (state.read_json(FIXTURES / "current.json"),
            state.read_json(FIXTURES / "reviews.json"))


def build_synthetic_workspace(root, current, reviews):
    refs = [current[k] for k in state.GLOBAL_REFS]
    for opt in state.OPTIONAL_GLOBAL_REFS:
        if current.get(opt):
            refs.append(current[opt])
    refs += current["recent_logs"]
    for c in current["courses"]:
        refs += [c[k] for k in state.COURSE_REFS if k in c]
    for r in reviews["items"]:
        refs += r["evidence_paths"] + ([r["import_source"]] if r.get("import_source") else [])
        refs += [d["evidence_path"] for d in r.get("deferrals", [])]
    refs += ["AGENTS.md", "system/PROTOCOL.md"]
    refs += [f".claude/skills/{name}/SKILL.md" for name in state.SHARED_SKILLS]
    for ref in refs:
        p = root / ref
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("fixture\n", encoding="utf-8")
    (root / "CLAUDE.md").symlink_to("AGENTS.md")
    (root / ".agents/skills").mkdir(parents=True, exist_ok=True)
    for name in state.SHARED_SKILLS:
        (root / f".agents/skills/{name}").symlink_to(f"../../.claude/skills/{name}")
    (root / "curriculum").mkdir(parents=True, exist_ok=True)
    (root / "curriculum/registry.md").write_text(
        "\n".join(f"`{c['course_id']}`" for c in current["courses"]) + "\n", encoding="utf-8"
    )
    (root / "state").mkdir(exist_ok=True)
    state.write_json(root / "state/current.json", current)
    state.write_json(root / "state/reviews.json", reviews)
    (root / "MEMORY.md").write_text(state.render(current, reviews), encoding="utf-8")
    for c in current["courses"]:
        if "progress" in c:
            progress = {"schema_version": 1, "course": c["course_id"], "items": {}}
            state.write_json(root / c["progress"], progress)
            (root / c["status_detail"]).write_text(
                state.render_status(c, progress, state.current_ids(root, c)), encoding="utf-8"
            )


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        self.current, self.reviews = load_fixture()

    def test_today_is_computed_and_completed_items_do_not_return(self):
        p = state.plan(self.current, self.reviews, ON)
        self.assertEqual(p["counts"], {"total": 17, "open": 14, "completed": 3, "frozen": 0,
                                       "overdue": 6, "due": 4, "scheduled": 4})
        later = state.plan(self.current, self.reviews, LATER)
        self.assertEqual(later["counts"]["open"], 14)
        self.assertEqual(later["counts"]["overdue"], 14)

    def test_selection_and_budget_stay_within_the_focus_course(self):
        p = state.plan(self.current, self.reviews, ON)
        self.assertEqual(p["focus_course"], "algorithms-princeton")
        self.assertEqual([r["review_id"] for r in p["selected_questions"]],
                         ["rv.demo.alg.q1", "rv.demo.alg.q2"])
        listed = p["selected_questions"] + p["remaining_due_questions"]
        self.assertEqual({r["course"] for r in listed}, {"algorithms-princeton"})
        self.assertEqual(p["due_by_course"], {"stanford-cs144": 4, "algorithms-princeton": 3})
        # CS144's next-session commitment waits for a CS144 session instead of taking an Algorithms slot.
        cs144 = state.plan(self.current | {"focus_course": "stanford-cs144"}, self.reviews, ON)
        self.assertEqual(cs144["selected_questions"][0]["review_id"], "rv.demo.cs144.commit")
        self.assertEqual({r["course"] for r in cs144["selected_questions"] + cs144["remaining_due_questions"]},
                         {"stanford-cs144"})
        # An aged high review in CS144 does not enlarge an Algorithms session's budget.
        next(r for r in self.reviews["items"] if r["review_id"] == "rv.demo.cs144.deferred_high")["first_due_on"] = "2026-01-01"
        p = state.plan(self.current, self.reviews, ON)
        self.assertEqual((p["pressure"], p["question_budget"]), ("backlog", 2))

    def test_paused_course_freezes_its_open_reviews_without_changing_them(self):
        baseline = state.plan(self.current, self.reviews, LATER)
        before = deepcopy(self.reviews)
        next(c for c in self.current["courses"] if c["course_id"] == "algorithms-princeton")["status"] = "paused"
        frozen = [r for r in self.reviews["items"] if r["lifecycle"] == "open" and r["course"] == "algorithms-princeton"]
        p = state.plan(self.current, self.reviews, LATER, ["uf-edit", "code-change", "semantic-change"])
        counts = p["counts"]
        self.assertGreater(len(frozen), 0)
        self.assertEqual(counts["frozen"], len(frozen))
        self.assertEqual(counts["open"], baseline["counts"]["open"])
        self.assertEqual(counts["overdue"] + counts["due"] + counts["scheduled"] + counts["frozen"], counts["open"])
        self.assertEqual(counts["overdue"], baseline["counts"]["overdue"] - len(frozen))
        self.assertEqual(p["frozen_by_course"], {"algorithms-princeton": len(frozen)})
        listed = (p["selected_questions"] + p["remaining_due_questions"]
                  + p["eligible_observations"] + p["waiting_for_carrier"])
        self.assertTrue(listed)
        self.assertNotIn("algorithms-princeton", {r["course"] for r in listed})
        self.assertEqual(sum(p["open_by_kind"].values()), counts["open"] - counts["frozen"])
        self.assertEqual(self.reviews, before)

    def test_observations_require_a_real_carrier_and_do_not_take_question_slots(self):
        p = state.plan(self.current, self.reviews, ON)
        self.assertEqual(len(p["waiting_for_carrier"]), 3)
        ready = state.plan(self.current, self.reviews, ON, ["uf-edit", "code-change", "semantic-change"])
        self.assertEqual(len(ready["eligible_observations"]), 3)
        self.assertEqual(ready["waiting_for_carrier"], [])
        self.assertEqual(ready["selected_questions"], p["selected_questions"])

    def test_future_commitment_is_not_selected_early(self):
        for r in self.reviews["items"]:
            if r["must_next_session"]:
                r["due_on"] = "2026-02-01"
        p = state.plan(self.current, self.reviews, ON)
        self.assertTrue(all(r["due_on"] <= ON for r in p["selected_questions"]))

    def test_first_due_retains_aging_even_after_rescheduling(self):
        self.current["focus_course"] = "stanford-cs144"
        r = next(r for r in self.reviews["items"] if r["review_id"] == "rv.demo.cs144.deferred_high")
        r["first_due_on"] = "2026-01-01"
        self.assertEqual(state.plan(self.current, self.reviews, ON)["pressure"], "high-over-7-days")

    def test_deferred_high_is_prioritized_without_a_manual_commitment_flag(self):
        self.current["focus_course"] = "stanford-cs144"
        for r in self.reviews["items"]:
            r["must_next_session"] = False
        r = next(r for r in self.reviews["items"] if r["review_id"] == "rv.demo.cs144.deferred_high")
        r["due_on"] = ON
        p = state.plan(self.current, self.reviews, ON)
        self.assertEqual(p["selected_questions"][0]["review_id"], r["review_id"])
        r["defer_count"] = None
        r["deferrals"] = [{"recorded_on": "2026-01-14", "due_on": ON}]
        self.assertEqual(state.plan(self.current, self.reviews, ON)["selected_questions"][0]["review_id"], r["review_id"])

    def test_duplicate_id_bad_date_and_carrier_are_rejected(self):
        for mutation in (lambda r: r["items"].append(deepcopy(r["items"][0])),
                         lambda r: r["items"][0].update(due_on="2026-02-30"),
                         lambda r: r["items"][0].update(mode="observation", carrier=None)):
            bad = deepcopy(self.reviews)
            mutation(bad)
            self.assertTrue(state.validate_data(self.current, bad))

    def test_unexplained_deferral_and_string_commitment_are_rejected(self):
        self.reviews["items"][0]["deferrals"] = [{"due_on": "2026-01-16"}]
        self.assertTrue(state.validate_data(self.current, self.reviews))
        self.reviews["items"][0]["deferrals"] = []
        self.reviews["items"][0]["must_next_session"] = "false"
        self.assertTrue(state.validate_data(self.current, self.reviews))

    def test_delegated_criterion_cannot_also_remain_on_parent(self):
        r = next(r for r in self.reviews["items"] if r["review_id"] == "rv.demo.cs144.parent")
        r["remaining_criteria"].append({"criterion_id": "ownership", "target": "duplicate"})
        self.assertTrue(state.validate_data(self.current, self.reviews))

    def test_planning_and_rendering_do_not_modify_mastery_or_review_state(self):
        original = deepcopy((self.current, self.reviews))
        state.plan(self.current, self.reviews, LATER)
        output = state.render(self.current, self.reviews)
        self.assertLess(len(output.encode()), 15000)
        self.assertEqual(original, (self.current, self.reviews))

    def test_missing_evidence_and_stale_view_are_detected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            build_synthetic_workspace(root, self.current, self.reviews)
            self.assertEqual(state.check(root, self.current, self.reviews), [])
            (root / "MEMORY.md").write_text("outdated", encoding="utf-8")
            self.assertTrue(any("differs" in e for e in state.check(root, self.current, self.reviews)))
            bad = deepcopy(self.reviews)
            bad["items"][0]["evidence_paths"] = ["learning-log/missing-evidence.md"]
            self.assertTrue(any("missing-evidence" in e for e in state.check(root, self.current, bad)))


class SourceRefreshTests(unittest.TestCase):
    def _write_synthetic_inputs(self, inputs):
        for filename, count in (("part1.md", 13), ("part2.md", 14)):
            lines = [f"## There are {count} modules"]
            for idx in range(count):
                lines.append(f"### Synthetic Module {idx}")
                lines.append("##### Videos")
                lines.append(f"*   Topic {idx} Overview • 10 minutes")
                lines.append("##### Readings")
                lines.append(f"*   Topic {idx} Slides • 5 minutes")
            (inputs / filename).write_text("\n".join(lines) + "\n", encoding="utf-8")
        for name, pages in SLIDE_DECKS:
            (inputs / f"{name}.txt").write_text(
                "\f".join(f"{name} page {i}" for i in range(1, pages + 1)) + "\f",
                encoding="utf-8",
            )

    def test_offline_refresh_preserves_progress_and_reports_source_change(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            root, inputs = base / "workspace", base / "inputs"
            course = root / "curriculum/algorithms-princeton"
            inputs.mkdir(parents=True)
            shutil.copytree(ROOT / "curriculum/examples/algorithms-princeton/coverage", course / "coverage")
            (course / "AUDIT.json").write_text('{"historical":true}\n', encoding="utf-8")
            self._write_synthetic_inputs(inputs)
            before = {str(p.relative_to(course)): hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in (course / "coverage").glob("*.md")}
            command = ["node", str(ROOT / "scripts/build-algorithms-coverage.mjs"),
                       "--source-dir", str(inputs), "--repo-root", str(root), "--captured-on", "2026-01-15"]
            # First run establishes baseline source-inventory without touching coverage/.
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            after = {str(p.relative_to(course)): hashlib.sha256(p.read_bytes()).hexdigest()
                     for p in (course / "coverage").glob("*.md")}
            self.assertEqual(before, after)
            self.assertEqual((course / "AUDIT.json").read_text(encoding="utf-8"), '{"historical":true}\n')
            generated = course / "source-inventory"
            self.assertNotIn("Learning status", (generated / "index.md").read_text(encoding="utf-8"))
            self.assertNotIn("not-started", (generated / "alg-p1.m01.md").read_text(encoding="utf-8"))
            self.assertEqual(state.read_json(generated / "AUDIT.json")["source_captured_on"], "2026-01-15")
            self.assertEqual(len(state.read_json(generated / "inventory.json")["input_sha256"]), 28)
            # Repeating identical inputs does not manufacture a source change.
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(state.read_json(generated / "CHANGES.json")["requires_reconciliation"])
            # A content change with an unchanged page title is still caught by its input hash.
            deck = inputs / "15UnionFind.txt"
            deck.write_text(
                deck.read_text(encoding="utf-8").replace("15UnionFind page 1", "15UnionFind page 1\nChanged body", 1),
                encoding="utf-8",
            )
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            changes = state.read_json(generated / "CHANGES.json")
            self.assertTrue(changes["requires_reconciliation"])
            self.assertTrue(changes["input_hashes_changed"])
            self.assertEqual(changes["identity_changes"], [])
            self.assertTrue(list((generated / "history").glob("*.json")))
            # Empty source pages fail without affecting learner progress.
            deck.write_text("\f".join([" "] * 10) + "\f", encoding="utf-8")
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(before, {str(p.relative_to(course)): hashlib.sha256(p.read_bytes()).hexdigest()
                                      for p in (course / "coverage").glob("*.md")})


if __name__ == "__main__":
    unittest.main()
