"""Tests for the offline temporal-gate review and its synthetic display."""
import unittest
from pathlib import Path
import review_temporal_gate as review

class TemporalReviewTests(unittest.TestCase):
    def test_exact_decisions(self):
        rows=review.replay()["timeline"]
        self.assertEqual([r["original_decision"] for r in rows],
                         ["BASELINE","BACKOFF","INVESTIGATE","WATCH","BACKOFF","INVESTIGATE","WATCH"])
        self.assertEqual([r["guarded_decision"] for r in rows],
                         ["BASELINE","BACKOFF","BACKOFF","INVESTIGATE","BACKOFF","BACKOFF","INVESTIGATE"])
    def test_watermark_and_economic_state_are_separate(self):
        rows=review.replay()["timeline"]
        self.assertEqual([r["guarded_last_complete_slot"] for r in rows],[100,100,100,104,104,104,105])
        self.assertEqual([r["guarded_last_seen_slot"] for r in rows],[100,103,103,104,104,104,105])
    def test_delays_and_reasons(self):
        rows=review.replay()["timeline"]
        self.assertEqual([r["guarded_next_seconds"] for r in rows],[120,240,480,60,240,480,60])
        self.assertEqual(rows[2]["gate_category"],"slot_below_watermark")
        self.assertEqual(rows[5]["gate_category"],"observation_not_new")
    def test_render_synthetic_only(self):
        data=review.replay()
        page=review.render(data)
        self.assertIn("Synthetic supplemental review",page)
        self.assertEqual(page.count('class="difference"'),4)
        self.assertNotIn("<script",page)
        data["mode"]="live"
        with self.assertRaises(ValueError):review.render(data)
    def test_static_review_matches_generator(self):
        root=Path(review.__file__).resolve().parent
        self.assertEqual((root/"docs/temporal-gate.html").read_text(),review.render(review.replay()))

if __name__=="__main__":unittest.main()
