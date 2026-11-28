# Test cases for analyzer.py  (run with:  python test_analyzer.py)
import os
import tempfile
import unittest
from unittest.mock import patch

import analyzer


def make_csv(text):
    """Create a temporary CSV file and return its path."""
    handle, path = tempfile.mkstemp(suffix=".csv")
    with os.fdopen(handle, "w", newline="") as f:
        f.write(text)
    return path


def sample_scores():
    scores, _ = analyzer.load_scores("scores.csv")
    return scores


class TestValidation(unittest.TestCase):
    def test_01_valid_marks(self):
        self.assertTrue(analyzer.is_valid_marks(18, 20))

    def test_02_marks_above_max_rejected(self):
        self.assertFalse(analyzer.is_valid_marks(25, 20))

    def test_03_negative_marks_rejected(self):
        self.assertFalse(analyzer.is_valid_marks(-1, 20))

    def test_04_zero_max_rejected(self):
        self.assertFalse(analyzer.is_valid_marks(0, 0))

    def test_05_nan_rejected(self):
        self.assertFalse(analyzer.is_valid_marks(float("nan"), 20))

    def test_06_read_number_retries_on_text(self):
        with patch("builtins.input", side_effect=["abc", "", "nan", "12.5"]):
            with patch("builtins.print"):
                self.assertEqual(analyzer.read_number("x: "), 12.5)


class TestDecisionTrees(unittest.TestCase):
    def test_07_status_boundaries(self):
        self.assertEqual(analyzer.status_decision(80), "STRONG")
        self.assertEqual(analyzer.status_decision(79.9), "AVERAGE")
        self.assertEqual(analyzer.status_decision(65), "AVERAGE")
        self.assertEqual(analyzer.status_decision(64.9), "WEAK")

    def test_08_revision_each_branch(self):
        self.assertEqual(analyzer.revision_decision(60, 0, 0), "weak average")
        self.assertEqual(analyzer.revision_decision(80, -20, 0), "dropped 20.0 points")
        self.assertEqual(analyzer.revision_decision(70, 0, 2), "weak in 2 tests")
        self.assertIsNone(analyzer.revision_decision(70, 3, 1))

    def test_09_drop_boundary(self):
        self.assertIsNone(analyzer.revision_decision(70, -5, 0))       # exactly -5 is allowed
        self.assertIsNotNone(analyzer.revision_decision(70, -5.1, 0))


class TestClasses(unittest.TestCase):
    def test_10_score_percent_and_lost(self):
        s = analyzer.Score("Test 1", "Algebra", 8, 10)
        self.assertEqual(s.percent(), 80)
        self.assertEqual(s.marks_lost(), 2)

    def test_11_topic_calculations(self):
        t = analyzer.Topic("Series")
        for test, marks in (("Test 1", 43), ("Test 2", 37), ("Test 3", 36)):
            t.add(analyzer.Score(test, "Series", marks, 50))
        self.assertAlmostEqual(t.average(), 77.33, places=1)
        self.assertAlmostEqual(t.change(), -14.0, places=5)
        self.assertEqual(t.weak_count(), 0)
        self.assertEqual(t.status(), "AVERAGE")
        self.assertEqual(t.revision_reason(), "dropped 14.0 points")

    def test_12_encapsulation_scores_are_private(self):
        t = analyzer.Topic("A")
        t.add(analyzer.Score("Test 1", "A", 5, 10))
        with self.assertRaises(AttributeError):
            t.__scores                                   # private, not reachable directly
        t.percents().append(99)                          # changing the copy ...
        self.assertEqual(t.percents(), [50.0])           # ... does not change the topic

    def test_13_single_test_topic_has_zero_change(self):
        t = analyzer.Topic("Algebra")
        t.add(analyzer.Score("Test 1", "Algebra", 7, 10))
        self.assertEqual(t.change(), 0)
        self.assertIsNone(t.revision_reason())

    def test_14_inheritance(self):
        topics = analyzer.build_topics(sample_scores())
        self.assertTrue(isinstance(analyzer.ConsoleReport(topics), analyzer.Report))
        self.assertTrue(isinstance(analyzer.FileReport(topics), analyzer.Report))
        with self.assertRaises(NotImplementedError):
            analyzer.Report(topics).show()               # the base class has no show()


class TestAnalysisOnSampleData(unittest.TestCase):
    def setUp(self):
        self.topics = analyzer.build_topics(sample_scores())
        self.report = analyzer.ConsoleReport(self.topics)

    def test_15_ranking_order(self):
        order = [t.name for t in self.report.topics]
        self.assertEqual(order, ["Matrices", "Series", "Calculus", "Differentiation", "Probability"])

    def test_16_summary_lists(self):
        text = "\n".join(self.report.lines())
        self.assertIn("Weak topics    : Differentiation, Probability", text)
        self.assertIn("Strong topics  : Matrices", text)
        self.assertIn("Repeated weak  : Differentiation, Probability", text)
        self.assertIn("Needs revision : Series, Differentiation, Probability", text)

    def test_17_test_summary_values(self):
        rows = analyzer.test_summary(sample_scores())
        self.assertEqual([r[0] for r in rows], ["Test 1", "Test 2", "Test 3"])
        self.assertAlmostEqual(rows[0][1], 72.0)
        self.assertAlmostEqual(rows[2][1], 72.8)
        self.assertEqual(rows[0][3], "Probability")

    def test_18_insights(self):
        notes = " ".join(analyzer.insights(sample_scores()))
        self.assertIn("72.0% (Test 1) to 72.8% (Test 3)", notes)
        self.assertIn("Most marks were lost in Probability: 64 of 208", notes)
        self.assertIn("56.7% of all marks lost", notes)

    def test_19_file_report_writes_file(self):
        path = os.path.join(tempfile.mkdtemp(), "r.txt")
        with patch("builtins.print"):
            analyzer.FileReport(self.topics, path).show()
        with open(path) as f:
            self.assertIn("STUDENT WEAKNESS REPORT", f.read())


class TestFiles(unittest.TestCase):
    def test_20_missing_file_gives_empty(self):
        self.assertEqual(analyzer.load_scores("no_such_file.csv"), ([], 0))

    def test_21_header_only_file(self):
        path = make_csv("test,topic,marks,max_marks\n")
        self.assertEqual(analyzer.load_scores(path), ([], 0))
        os.remove(path)

    def test_22_bad_rows_are_skipped_not_crash(self):
        path = make_csv("test,topic,marks,max_marks\n"
                        "Test 1,Matrices,18,20\n"
                        "Test 1,Series,,20\n"            # blank marks
                        "Test 1,Calculus,abc,20\n"       # text marks
                        "Test 1,Probability,30,20\n"     # marks > max
                        "Test 1,Algebra\n"               # missing columns
                        "\n")                            # blank line
        scores, skipped = analyzer.load_scores(path)
        self.assertEqual(len(scores), 1)
        self.assertEqual(skipped, 4)
        os.remove(path)

    def test_23_save_writes_header_once(self):
        path = make_csv("")
        os.remove(path)
        analyzer.save_rows([["Test 1", "Algebra", 8, 10]], path)
        analyzer.save_rows([["Test 2", "Algebra", 9, 10]], path)
        with open(path) as f:
            lines = f.read().splitlines()
        self.assertEqual(lines[0], "test,topic,marks,max_marks")
        self.assertEqual(len(lines), 3)
        os.remove(path)


class TestAddScores(unittest.TestCase):
    def setUp(self):
        self.old_dir = os.getcwd()
        self.tmp = tempfile.mkdtemp()
        os.chdir(self.tmp)

    def tearDown(self):
        os.chdir(self.old_dir)

    def test_24_add_with_invalid_then_valid_marks(self):
        inputs = ["test 1", "algebra", "10", "15", "-2", "8", ""]
        with patch("builtins.input", side_effect=inputs), patch("builtins.print"):
            analyzer.add_scores()
        scores, _ = analyzer.load_scores()
        self.assertEqual([(s.test, s.topic, s.marks, s.max_marks) for s in scores],
                         [("Test 1", "Algebra", 8.0, 10.0)])

    def test_25_duplicate_topic_in_same_test_rejected(self):
        inputs = ["Test 1", "Algebra", "10", "8", "Algebra", "Graphs", "10", "6", ""]
        with patch("builtins.input", side_effect=inputs), patch("builtins.print"):
            analyzer.add_scores()
        scores, _ = analyzer.load_scores()
        self.assertEqual([s.topic for s in scores], ["Algebra", "Graphs"])

    def test_26_empty_test_name_saves_nothing(self):
        with patch("builtins.input", side_effect=["   "]), patch("builtins.print"):
            analyzer.add_scores()
        self.assertFalse(os.path.exists("scores.csv"))

    def test_27_screens_with_no_data_do_not_crash(self):
        for screen in (analyzer.show_report, analyzer.show_history, analyzer.show_revise_first,
                       analyzer.show_test_summary, analyzer.save_report_file):
            with patch("builtins.print") as fake_print:
                screen()
            fake_print.assert_called_with("No data yet. Please add scores first.")


if __name__ == "__main__":
    unittest.main(verbosity=2)
