"""Results compared with calculations by hand and with a second program (SC-003, R1 to R4)."""

import random
from decimal import ROUND_HALF_UP, Decimal, getcontext

import pytest

from erp.modules.exams import rules

BANDS = [
    {"grade": g, "from_percent": p}
    for g, p in (("A1", 91), ("A2", 81), ("B1", 71), ("B2", 61), ("C", 33), ("E", 0))
]


def part(id_, maximum=100, pass_mark=None, name="Theory"):
    needed = None if pass_mark is None else pass_mark * 100
    return {"id": id_, "name": name, "maximum": maximum * 100, "pass_mark": needed}


def exam(id_, weight=100, **subjects):
    return {"id": id_, "name": id_, "weight": weight * 100, "subjects": subjects}


def made(kind, *exams, subjects=("maths",), decimals=0, pass_percent=33, uncounted=()):
    return {
        "kind": kind,
        "pass_percent": pass_percent * 100,
        "decimals": decimals,
        "bands": BANDS,
        "subjects": [{"id": s, "name": s, "counted": s not in uncounted} for s in subjects],
        "exams": list(exams),
    }


def result(plan, applies=None, **marks):
    found = {
        k: (v, None) if isinstance(v, str) else ("mark", round(v * 100)) for k, v in marks.items()
    }
    everything = {e["id"] for e in plan["exams"]}
    takes = {s["id"] for s in plan["subjects"]}
    return rules.calculate(plan, found, takes, everything if applies is None else applies)


@pytest.mark.parametrize(
    ("mark", "decimals", "percent", "grade"),
    [
        (90.5, 0, 91, "A1"), (90.49, 0, 90, "A2"), (90.5, 1, 90.5, "A2"), (91, 1, 91, "A1"),
        (32.5, 0, 33, "C"), (32.49, 0, 32, "E"), (32.99, 2, 32.99, "E"), (100, 0, 100, "A1"),
        (0, 0, 0, "E"),
    ],
)  # fmt: skip
def test_the_shown_figure_decides_the_grade(mark, decimals, percent, grade):
    found = result(made("exam", exam("e", maths=[part("t")]), decimals=decimals), t=mark)
    assert (found["percent"], found["grade"]) == (percent, grade)
    assert found["passed"] == (percent >= 33)


def test_theory_and_practical_with_their_own_pass_marks():
    plan = made("exam", exam("e", maths=[part("t", 80, 26), part("p", 20, 7, "Practical")]))
    assert result(plan, t=60, p=18)["percent"] == 78
    failed = result(plan, t=70, p=6)
    assert (failed["percent"], failed["passed"]) == (76, False)
    assert result(plan, t=26, p=7)["passed"] is True


def test_absent_counts_as_zero_and_exempt_does_not_count():
    plan = made("exam", exam("e", maths=[part("t", 80), part("p", 20, name="Practical")]))
    absent = result(plan, t=80, p="absent")
    assert (absent["percent"], absent["passed"]) == (80, False)
    exempt = result(plan, t=40, p="exempt")
    assert (exempt["percent"], exempt["passed"]) == (50, True)
    nothing = result(plan, t="exempt", p="exempt")
    assert (nothing["percent"], nothing["passed"], nothing["left_out"]) == (None, None, ["e"])


def test_in_a_year_the_total_decides_about_an_absence():
    plan = made("year", exam("h", 40, maths=[part("t1")]), exam("a", 60, maths=[part("t2")]))
    found = result(plan, t1="absent", t2=80)
    assert (found["percent"], found["passed"]) == (48, True)
    assert result(plan, t1=50, t2=80)["percent"] == 68


def test_exams_before_joining_share_their_weight():
    plan = made(
        "year",
        exam("u", 10, maths=[part("t0", 25)]),
        exam("h", 30, maths=[part("t1")]),
        exam("a", 60, maths=[part("t2")]),
    )
    found = result(plan, applies={"h", "a"}, t1=60, t2=90)
    assert (found["percent"], found["left_out"]) == (80, ["u"])
    assert [e["weight"] for e in found["subjects"][0]["exams"]] == [33.33, 66.67]


def test_parts_of_a_year_are_added_by_name():
    plan = made(
        "year",
        exam("h", 50, maths=[part("t1", 80, 27), part("p1", 20, 7, "Practical")]),
        exam("a", 50, maths=[part("t2", 80, 27), part("p2", 20, 7, "Practical")]),
    )
    assert result(plan, t1=20, p1=20, t2=34, p2=5)["passed"] is True
    assert result(plan, t1=20, p1=20, t2=33, p2=20)["passed"] is False


def test_an_exam_total_uses_all_marks_and_a_year_total_the_average():
    both = ("maths", "art")
    one = exam("e", maths=[part("m", 100)], art=[part("a", 50)])
    assert result(made("exam", one, subjects=both), m=90, a=20)["percent"] == 73
    assert result(made("year", one, subjects=both), m=90, a=20)["percent"] == 65
    alone = result(made("exam", one, subjects=both, uncounted=("art",)), m=90, a=0)
    assert (alone["percent"], alone["passed"], len(alone["subjects"])) == (90, True, 2)


def test_only_subjects_of_the_student():
    one = exam("e", maths=[part("m")], art=[part("a")])
    plan = made("exam", one, subjects=("maths", "art"))
    found = rules.calculate(plan, {"m": ("mark", 5000)}, {"maths"}, {"e"})
    assert [s["name"] for s in found["subjects"]] == ["maths"]


def test_a_missing_mark_is_never_zero():
    plan = made("exam", exam("e", maths=[part("t"), part("p", 20, name="Practical")]))
    found = result(plan, t=50)
    assert found["percent"] == 50
    assert found["subjects"][0]["exams"][0]["parts"][1]["state"] == "missing"


def test_ranks_share_places():
    found = rules.ranks({"a": 90.0, "b": 95.0, "c": 90.0, "d": 80.0, "e": None})
    assert found == {"b": 1, "a": 2, "c": 2, "d": 4, "e": None}


def test_shares_of_a_term():
    assert rules.term_shares({"u": 1000, "h": 3000}) == {"u": 25.0, "h": 75.0}
    assert rules.term_shares({"x": 0}) == {"x": 0.0}


def test_times():
    assert rules.overlap(("09:00", "12:00"), ("11:59", "13:00"))
    assert not rules.overlap(("09:00", "12:00"), ("12:00", "13:00"))


# A second calculation, written separately: decimals with 60 places instead of fractions.


def by_hand(plan, marks, applies):
    getcontext().prec = 60
    unit = Decimal(1).scaleb(-plan["decimals"])
    rows, good = {}, []
    for subject in plan["subjects"]:
        exams, sums, wanted, away = [], [Decimal(0), Decimal(0)], {}, False
        for e in plan["exams"]:
            if e["id"] not in applies:
                continue
            own = [(p, *marks[p["id"]]) for p in e["subjects"].get(subject["id"], [])]
            own = [x for x in own if x[1] != "exempt"]
            if not own:
                continue
            got = Decimal(sum(v or 0 for _, _, v in own))
            most = Decimal(sum(p["maximum"] for p, _, _ in own))
            exams.append((Decimal(e["weight"]), got * 100 / most))
            sums = [sums[0] + got, sums[1] + most]
            away = away or any(s == "absent" for _, s, _ in own)
            for p, _, v in own:
                if p["pass_mark"] is not None:
                    have, need = wanted.get(p["name"], (0, 0))
                    wanted[p["name"]] = (have + (v or 0), need + p["pass_mark"])
        if not exams:
            continue
        share = sum(w * s for w, s in exams) / sum(w for w, _ in exams)
        percent = share.quantize(unit, ROUND_HALF_UP)
        ok = percent * 100 >= plan["pass_percent"] and all(h >= n for h, n in wanted.values())
        if plan["kind"] == "exam" and away:
            ok = False
        rows[subject["id"]] = (float(percent), ok)
        if subject["counted"]:
            good.append((share, sums, ok))
    if not good:
        return rows, None, None
    if plan["kind"] == "exam":
        total = sum(s[0] for _, s, _ in good) * 100 / sum(s[1] for _, s, _ in good)
    else:
        total = sum(s for s, _, _ in good) / len(good)
    return rows, float(total.quantize(unit, ROUND_HALF_UP)), all(ok for _, _, ok in good)


def test_thousands_of_random_plans_agree_with_the_second_calculation():
    rng = random.Random(6)
    for _ in range(4000):
        kind = rng.choice(["exam", "term", "year"])
        subjects = [f"s{i}" for i in range(rng.randint(1, 6))]
        exams, marks = [], {}
        for number in range(1 if kind == "exam" else rng.randint(1, 5)):
            own = {}
            for s in subjects:
                parts = []
                for name in rng.sample(["Theory", "Practical", "Internal"], rng.randint(0, 3)):
                    maximum = rng.choice([10, 20, 25, 30, 70, 80, 100])
                    needed = rng.choice([None, maximum // 3])
                    row = part(f"{number}{s}{name}", maximum, needed, name)
                    parts.append(row)
                    state = rng.choices(["mark", "absent", "exempt"], [8, 1, 1])[0]
                    step = rng.choice([1, 50, 100])
                    value = rng.randrange(0, maximum * 100 + 1, step)
                    marks[row["id"]] = (state, value if state == "mark" else None)
                if parts:
                    own[s] = parts
            exams.append(exam(f"e{number}", rng.randint(1, 60), **own))
        plan = made(
            kind, *exams, subjects=subjects, decimals=rng.randint(0, 2),
            uncounted=[s for s in subjects if rng.random() < 0.2],
        )  # fmt: skip
        applies = {e["id"] for e in exams if rng.random() < 0.85}
        found = rules.calculate(plan, marks, set(subjects), applies)
        rows, percent, passed = by_hand(plan, marks, applies)
        mine = {
            s["class_subject_id"]: (s["percent"], s["passed"])
            for s in found["subjects"]
            if s["percent"] is not None
        }
        assert mine == rows
        assert (found["percent"], found["passed"]) == (percent, passed)
