import tempfile
import unittest
import warnings
from pathlib import Path
from unittest.mock import patch

import pandas as pd

import eval_rag


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.out = self.root / "outputs"
        self.out.mkdir()
        (self.root / "eval").mkdir()
        self.root_patch = patch.object(eval_rag, "ROOT", self.root)
        self.out_patch = patch.object(eval_rag, "OUT", self.out)
        self.root_patch.start()
        self.out_patch.start()
        self.addCleanup(self.root_patch.stop)
        self.addCleanup(self.out_patch.stop)
        pd.DataFrame([
            {"COMMENTS": "Good", "sentiment": "positive", "theme": "service"},
            {"COMMENTS": "Costly", "sentiment": "negative", "theme": "price"},
        ]).to_csv(self.root / "eval" / "comment_hand_labels.csv", index=False)
        pd.DataFrame([
            {"COMMENTS": "Good", "sentiment": "positive", "theme": "service"},
            {"COMMENTS": "Good", "sentiment": "positive", "theme": "service"},
            {"COMMENTS": "Costly", "sentiment": "negative", "theme": "other"},
        ]).to_csv(self.out / "comments_labelled.csv", index=False)
        self.results = pd.DataFrame([{
            "mode": "hybrid", "chunk_size": 1200, "id": "R4",
            "expected": "19c|SQLcl", "answer": "NOT FOUND",
            "evidence_hit": True, "answer_correct": False, "citation_valid": False,
            "not_found_correct": None, "status": "ok", "error": "", "warnings": "",
            "seconds": 1.0, "source": "SH-README",
        }])

    def test_regeneration_preserves_r4_and_calculates_comment_scores(self):
        first = "\n".join(eval_rag.write_report(self.results))
        second = "\n".join(eval_rag.write_report(self.results))
        self.assertEqual(first, second)
        self.assertIn("NOT FOUND despite an evidence hit", first)
        self.assertIn("controlled prompt/temperature/context ablation", first)
        self.assertIn("Sentiment accuracy: 2/2 (100.0%)", first)
        self.assertIn("Theme accuracy: 1/2 (50.0%)", first)
        self.assertIn("Exact pair agreement: 1/2 (50.0%)", first)

    def test_r4_note_preserves_existing_warning(self):
        self.results.loc[0, "warnings"] = "Example warning"
        report = "\n".join(eval_rag.write_report(self.results))
        self.assertIn("Example warning; NOT FOUND despite an evidence hit", report)

    def test_missing_input_preserves_previous_results_with_warning(self):
        eval_rag.write_report(self.results)
        (self.out / "comments_labelled.csv").unlink()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            report = "\n".join(eval_rag.write_report(self.results))
            report = "\n".join(eval_rag.write_report(self.results))
        self.assertTrue(caught)
        self.assertIn("Theme accuracy: 1/2 (50.0%)", report)
        self.assertEqual(report.count("scores may be stale"), 1)

    def test_conflicting_predictions_do_not_overwrite_report(self):
        eval_rag.write_report(self.results)
        before = (self.out / "rag_eval_report.md").read_text(encoding="utf-8")
        pd.DataFrame([
            {"COMMENTS": "Good", "sentiment": "positive", "theme": "service"},
            {"COMMENTS": "Good", "sentiment": "negative", "theme": "service"},
        ]).to_csv(self.out / "comments_labelled.csv", index=False)
        with self.assertRaisesRegex(ValueError, "Conflicting predictions"):
            eval_rag.write_report(self.results)
        self.assertEqual(before, (self.out / "rag_eval_report.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
