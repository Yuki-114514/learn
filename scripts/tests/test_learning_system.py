"""Regression checks use isolated synthetic copies; no live learning state is mutated."""

from copy import deepcopy
import importlib.util
from pathlib import Path
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "scripts/fixtures/demo"
spec = importlib.util.spec_from_file_location("learning_state", ROOT / "scripts/learning_state.py")
state = importlib.util.module_from_spec(spec)
spec.loader.exec_module(state)

ON = "2026-01-15"
LATER = "2026-01-25"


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


if __name__ == "__main__":
    unittest.main()
