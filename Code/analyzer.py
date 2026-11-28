# "What Am I Weak At?" Analyzer - Final Project (Milestone 2)
# Course: Computational Thinking and Programming (2026CSAE100)
#
# Idea: store topic-wise marks of every test in scores.csv, then find each topic's
# average, its change since the first test, the weak / strong / repeated-weak
# topics, rank the topics and tell the student what to revise first.
#
# Design (small parts, each with one job):
#   1. Decision rules   - nested conditions (decision trees)
#   2. Classes          - Score, Topic, Report (+ ConsoleReport, FileReport)
#   3. Input checks     - read_number, is_valid_marks
#   4. File storage     - load_scores, save_rows
#   5. Analysis         - build_topics, test_summary, insights
#   6. Screens + menu   - add_scores, show_..., main
#
# Experiential Learning (EL) activities in this project:
#   EL Activity 3 - Problem decomposition : the problem is split into 8 sub-problems (see the report)
#   EL Activity 4 - Card sorting          : the six sections are the sorted piles (input, storage, processing, output)
#   EL Activity 5 - Decision tree design  : section 1 (nested conditions)
#   EL Activity 6 - Object modelling      : section 2 (classes, encapsulation, inheritance)
#   EL Activity 7 - Data interpretation   : section 5 (test_summary, insights) and show_chart()
# A web interface for the same logic is in web_app.py (Flask).

import csv
import math
import os

FILE_NAME = "scores.csv"
REPORT_FILE = "report.txt"
HEADER = ["test", "topic", "marks", "max_marks"]

STRONG = 80         # average of 80% and above -> STRONG
WEAK = 65           # average below 65%        -> WEAK
DROP = -5           # change below -5 points   -> needs revision
REPEAT_LIMIT = 2    # weak in 2 or more tests  -> repeated weak


# ---------------------------------------------------------------
# 1. DECISION RULES (EL Activity 5: nested conditions = decision trees)
# ---------------------------------------------------------------
def status_decision(average):
    """Decision tree 1: STRONG, WEAK or AVERAGE."""
    if average >= STRONG:
        return "STRONG"
    else:
        if average < WEAK:
            return "WEAK"
        else:
            return "AVERAGE"


def revision_decision(average, change, weak_count):
    """Decision tree 2: the reason to revise a topic, or None if not needed."""
    if average < WEAK:
        return "weak average"
    else:
        if change < DROP:
            return "dropped " + format(abs(change), ".1f") + " points"
        else:
            if weak_count >= REPEAT_LIMIT:
                return "weak in " + str(weak_count) + " tests"
            else:
                return None


# ---------------------------------------------------------------
# 2. CLASSES (EL Activity 6: objects, encapsulation, inheritance)
# ---------------------------------------------------------------
class Score:
    """Marks of one topic in one test (one row of scores.csv)."""

    def __init__(self, test, topic, marks, max_marks):
        self.test = test
        self.topic = topic
        self.marks = marks
        self.max_marks = max_marks

    def percent(self):
        return self.marks / self.max_marks * 100

    def marks_lost(self):
        return self.max_marks - self.marks


class Topic:
    """All scores of one topic. The list of scores is private (encapsulation)."""

    def __init__(self, name):
        self.name = name
        self.__scores = []                  # private: only methods of Topic use it

    def add(self, score):
        self.__scores.append(score)

    def percents(self):
        return [s.percent() for s in self.__scores]     # a new list (safe copy)

    def percent_in(self, test):
        for s in self.__scores:
            if s.test == test:
                return s.percent()
        return None                                      # topic not in that test

    def marks_lost(self):
        return sum(s.marks_lost() for s in self.__scores)

    def average(self):
        p = self.percents()
        return sum(p) / len(p)

    def change(self):
        p = self.percents()
        return p[-1] - p[0]                              # latest % - first %

    def weak_count(self):
        return sum(1 for p in self.percents() if p < WEAK)

    def status(self):
        return status_decision(self.average())

    def revision_reason(self):
        return revision_decision(self.average(), self.change(), self.weak_count())


class Report:
    """Base class: builds the report lines. Subclasses decide where to show them."""

    def __init__(self, topics):
        # ranking: strongest to weakest
        self.topics = sorted(topics, key=lambda t: t.average(), reverse=True)

    def lines(self):
        out = ["===== STUDENT WEAKNESS REPORT =====", "",
               "1. Topic ranking (strongest to weakest)",
               f"{'Rank':<5}{'Topic':<20}{'Avg %':>7}{'Change':>9}{'Weak in':>9}  Status"]
        for rank, t in enumerate(self.topics, 1):
            weak_in = str(t.weak_count()) + " of " + str(len(t.percents()))
            out.append(f"{rank:<5}{t.name:<20}{t.average():>7.1f}{t.change():>+9.1f}"
                       f"{weak_in:>9}  {t.status()}")

        groups = [
            ("Weak topics", [t.name for t in self.topics if t.status() == "WEAK"]),
            ("Strong topics", [t.name for t in self.topics if t.status() == "STRONG"]),
            ("Repeated weak", [t.name for t in self.topics if t.weak_count() >= REPEAT_LIMIT]),
            ("Needs revision", [t.name for t in self.topics if t.revision_reason()]),
            ("Improved", [t.name + " (" + format(t.change(), "+.1f") + ")"
                          for t in self.topics if t.change() > 0]),
            ("Declined", [t.name + " (" + format(t.change(), "+.1f") + ")"
                          for t in self.topics if t.change() < 0]),
        ]
        out += ["", "2. Summary"]
        for label, names in groups:
            out.append(f"{label:<15}: " + (", ".join(names) or "None"))
        out.append("===================================")
        return out

    def show(self):
        raise NotImplementedError("a subclass must define show()")


class ConsoleReport(Report):                # inheritance: ConsoleReport IS A Report
    def show(self):
        print()
        for line in self.lines():
            print(line)


class FileReport(Report):                   # inheritance: FileReport IS A Report
    def __init__(self, topics, file_name=REPORT_FILE):
        super().__init__(topics)
        self.file_name = file_name

    def show(self):
        try:
            with open(self.file_name, "w") as file:
                file.write("\n".join(self.lines()) + "\n")
            print("Report saved to", self.file_name)
        except OSError:
            print("Could not save", self.file_name)


# ---------------------------------------------------------------
# 3. INPUT CHECKS
# ---------------------------------------------------------------
def read_number(message):
    """Keep asking until the student types a valid finite number."""
    # Exception recovery: float() raises ValueError for text such as "abc",
    # which is caught, so the program prints a message and asks again.
    while True:
        try:
            value = float(input(message))
            if math.isfinite(value):        # rejects nan and inf
                return value
        except ValueError:
            pass
        print("Please enter a valid number.")


def is_valid_marks(marks, max_marks):
    """Rule: max marks > 0 and 0 <= marks <= max marks."""
    # Rejects nan and inf first, because comparisons with nan are always False.
    # After that: max marks must be positive and marks must lie from 0 to max.
    if not (math.isfinite(marks) and math.isfinite(max_marks)):
        return False
    return max_marks > 0 and 0 <= marks <= max_marks


# ---------------------------------------------------------------
# 4. FILE STORAGE (scores.csv)
# ---------------------------------------------------------------
def load_scores(file_name=FILE_NAME):
    """Read the CSV. Returns (list of Score objects, number of skipped rows).
    Broken rows are skipped instead of crashing the program."""
    # Corrupt-file recovery: a missing file gives an empty list, a short or
    # non-numeric row is skipped and counted, and an unreadable file prints
    # a message instead of crashing the program.
    scores = []
    skipped = 0
    if not os.path.exists(file_name):
        return scores, skipped

    try:
        with open(file_name, "r", newline="") as file:
            reader = csv.reader(file)
            next(reader, None)                      # skip the header line
            for line in reader:
                if not line:                        # blank line
                    continue
                try:
                    test = line[0].strip()
                    topic = line[1].strip()
                    marks = float(line[2])
                    max_marks = float(line[3])
                except (IndexError, ValueError):    # missing or non-numeric value
                    skipped += 1
                    continue
                if test == "" or topic == "" or not is_valid_marks(marks, max_marks):
                    skipped += 1
                    continue
                scores.append(Score(test, topic, marks, max_marks))
    except OSError:
        print("Could not read", file_name)

    return scores, skipped


def save_rows(rows, file_name=FILE_NAME):
    """Append rows to the CSV file (the header is written only once)."""
    is_new = not os.path.exists(file_name) or os.path.getsize(file_name) == 0
    try:
        with open(file_name, "a", newline="") as file:
            writer = csv.writer(file)
            if is_new:
                writer.writerow(HEADER)
            writer.writerows(rows)
        return True
    except OSError:
        print("Could not save to", file_name)
        return False


# ---------------------------------------------------------------
# 5. ANALYSIS (EL Activity 7: data interpretation)
# ---------------------------------------------------------------
def build_topics(scores):
    """Group the scores by topic: returns a list of Topic objects."""
    topics = {}
    for s in scores:
        topics.setdefault(s.topic, Topic(s.topic)).add(s)
    return list(topics.values())


def test_names(scores):
    """Names of the tests in the order they were added."""
    names = []
    for s in scores:
        if s.test not in names:
            names.append(s.test)
    return names


def test_summary(scores):
    """One row per test: (test, overall %, marks lost, weakest topic, its %)."""
    # For each test: the overall percentage is the mean of its topic percentages,
    # marks lost are added up, and the weakest topic is the one with the lowest %.
    rows = []
    for test in test_names(scores):
        group = [s for s in scores if s.test == test]
        overall = sum(s.percent() for s in group) / len(group)
        lost = sum(s.marks_lost() for s in group)
        weakest = min(group, key=lambda s: s.percent())
        rows.append((test, overall, lost, weakest.topic, weakest.percent()))
    return rows


def insights(scores):
    """Key insights found in the data, as a list of sentences."""
    # Mark-loss concentration: finds the topic that lost the most marks and the
    # share of all lost marks that the weak topics account for. Insights about
    # change over time need at least two tests, so they are skipped otherwise.
    topics = build_topics(scores)
    rows = test_summary(scores)
    notes = []

    if len(rows) >= 2:
        notes.append(f"Overall average moved from {rows[0][1]:.1f}% ({rows[0][0]}) "
                     f"to {rows[-1][1]:.1f}% ({rows[-1][0]}).")
        best = max(topics, key=lambda t: t.change())
        worst = min(topics, key=lambda t: t.change())
        notes.append(f"Topic changes are bigger than the overall change: best {best.name} "
                     f"({best.change():+.1f}), worst {worst.name} ({worst.change():+.1f}).")

    total_lost = sum(s.marks_lost() for s in scores)
    if total_lost > 0:
        top = max(topics, key=lambda t: t.marks_lost())
        notes.append(f"Most marks were lost in {top.name}: {top.marks_lost():g} of "
                     f"{total_lost:g} ({top.marks_lost() / total_lost * 100:.1f}%).")
        weak = [t for t in topics if t.status() == "WEAK"]
        if weak:
            share = sum(t.marks_lost() for t in weak) / total_lost * 100
            notes.append(f"The weak topics ({', '.join(t.name for t in weak)}) account "
                         f"for {share:.1f}% of all marks lost.")
    return notes


# ---------------------------------------------------------------
# 6. SCREENS AND MENU
# ---------------------------------------------------------------
def add_scores():
    test = input("Test name (example: Test 4): ").strip().title()
    if test == "":
        print("Test name cannot be empty.")
        return

    # topics already saved for this test (to stop duplicates)
    scores, _ = load_scores()
    used = {s.topic for s in scores if s.test == test}

    new_rows = []
    while True:
        topic = input("Topic name (leave blank to finish): ").strip().title()
        if topic == "":
            break
        if topic in used:
            print(topic, "is already entered for", test + ". Use a different topic.")
            continue

        max_marks = read_number("Maximum marks: ")
        while max_marks <= 0:
            max_marks = read_number("Maximum marks must be greater than 0: ")

        marks = read_number("Marks obtained: ")
        while marks < 0 or marks > max_marks:
            marks = read_number("Marks must be between 0 and " + str(max_marks) + ": ")

        new_rows.append([test, topic, marks, max_marks])
        used.add(topic)
        print("Added.")

    if new_rows and save_rows(new_rows):
        print("Saved", len(new_rows), "topic(s) for", test + ".")
    else:
        print("Nothing was saved.")


def show_report():
    scores, _ = load_scores()
    if len(scores) == 0:
        print("No data yet. Please add scores first.")
        return
    ConsoleReport(build_topics(scores)).show()


def save_report_file():
    scores, _ = load_scores()
    if len(scores) == 0:
        print("No data yet. Please add scores first.")
        return
    FileReport(build_topics(scores)).show()


def show_history():
    """Table of the percentage scored in every test, topic by topic."""
    scores, _ = load_scores()
    if len(scores) == 0:
        print("No data yet. Please add scores first.")
        return

    tests = test_names(scores)
    print("\n===== SCORE HISTORY (%) =====")
    print(f"{'Topic':<20}" + "".join(f"{t:>10}" for t in tests))
    for topic in build_topics(scores):
        row = f"{topic.name:<20}"
        for t in tests:
            p = topic.percent_in(t)
            row += f"{p:>9.1f}%" if p is not None else f"{'-':>10}"
        print(row)


def show_revise_first():
    """Topics that need revision, weakest first, with the reason."""
    scores, _ = load_scores()
    if len(scores) == 0:
        print("No data yet. Please add scores first.")
        return

    to_revise = [t for t in build_topics(scores) if t.revision_reason()]
    to_revise.sort(key=lambda t: t.average())               # lowest first

    print("\n===== REVISE FIRST =====")
    if len(to_revise) == 0:
        print("Great! No topic needs revision right now.")
        return
    for number, t in enumerate(to_revise, 1):
        print(f"{number}. {t.name} ({t.average():.1f}%) - {t.revision_reason()}")


def show_test_summary():
    """Data interpretation: summary table of every test and the key insights."""
    scores, _ = load_scores()
    if len(scores) == 0:
        print("No data yet. Please add scores first.")
        return

    print("\n===== TEST SUMMARY =====")
    print(f"{'Test':<10}{'Overall %':>10}{'Marks lost':>12}  Weakest topic")
    for test, overall, lost, weakest, percent in test_summary(scores):
        print(f"{test:<10}{overall:>10.1f}{lost:>12g}  {weakest} ({percent:.1f}%)")

    print("\nKey insights")
    for number, note in enumerate(insights(scores), 1):
        print(f"{number}. {note}")


def show_chart():
    """Simple visualization: average % per topic and % in every test."""
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("Matplotlib is not installed. Run: pip install matplotlib")
        return

    scores, _ = load_scores()
    if len(scores) == 0:
        print("No data yet. Please add scores first.")
        return

    topics = sorted(build_topics(scores), key=lambda t: t.average(), reverse=True)
    tests = test_names(scores)

    figure, (left, right) = plt.subplots(1, 2, figsize=(12, 4.5))

    # left: average % by topic (red = weak)
    names = [t.name for t in topics]
    averages = [t.average() for t in topics]
    colours = ["#c0392b" if a < WEAK else "#16808a" for a in averages]
    left.barh(names[::-1], averages[::-1], color=colours[::-1])
    left.axvline(WEAK, color="grey", linestyle="--", label="Weak below " + str(WEAK) + "%")
    left.axvline(STRONG, color="green", linestyle="--", label="Strong from " + str(STRONG) + "%")
    left.set_xlim(0, 100)
    left.set_xlabel("Average %")
    left.set_title("Average % by topic")
    left.legend(loc="lower right", fontsize=8)

    # right: % in every test, weak zone shaded
    right.axhspan(0, WEAK, color="#c0392b", alpha=0.08)
    for t in topics:
        values = [t.percent_in(x) if t.percent_in(x) is not None else float("nan") for x in tests]
        right.plot(tests, values, marker="o", label=t.name)
    right.set_ylim(40, 100)
    right.set_ylabel("Percentage")
    right.set_title("Percentage in every test")
    right.legend(fontsize=8, ncol=2, loc="lower center")

    plt.tight_layout()
    plt.savefig("chart.png")
    print("Chart saved as chart.png")
    plt.show()


def main():
    scores, skipped = load_scores()
    print("What Am I Weak At? Analyzer -", len(scores), "records loaded.")
    if skipped > 0:
        print("Warning:", skipped, "invalid row(s) in", FILE_NAME, "were ignored.")

    while True:
        print("\n1. Add test scores")
        print("2. Show weakness report")
        print("3. Show score history")
        print("4. Show revise-first list")
        print("5. Show test summary and insights")
        print("6. Show charts")
        print("7. Save report to a text file")
        print("8. Exit")
        choice = input("Enter your choice: ").strip()

        if choice == "1":
            add_scores()
        elif choice == "2":
            show_report()
        elif choice == "3":
            show_history()
        elif choice == "4":
            show_revise_first()
        elif choice == "5":
            show_test_summary()
        elif choice == "6":
            show_chart()
        elif choice == "7":
            save_report_file()
        elif choice == "8":
            print("Bye!")
            break
        else:
            print("Wrong choice. Please enter a number from 1 to 8.")


if __name__ == "__main__":
    main()
