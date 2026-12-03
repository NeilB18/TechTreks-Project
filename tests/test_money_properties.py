"""Property tests for the money rules: random trips, checked against rules that must always hold.

Hypothesis generates the trips (people, expenses, split types, refunds, opt-outs) and shrinks any failure to the
smallest trip that breaks a rule. Offline, no model calls; about a second per test.
"""

from fractions import Fraction
from itertools import count

from hypothesis import given, settings, strategies as st

from trip_model.budget import spent
from trip_model.category import Category
from trip_model.expense import Expense
from trip_model.money import split_proportional
from trip_model.person import Person
from trip_model.trip import Trip

EXAMPLES = settings(max_examples=300, deadline=None)
SPENDING = [c for c in Category if c != Category.SETTLEMENT]
NAMES = ["aarav", "jake", "mia", "neil", "priya", "roger", "romir", "shriya"]

amounts = st.integers(min_value=0, max_value=500_000)  # up to $5,000, in cents
people_ids = st.lists(st.sampled_from(NAMES), min_size=1, max_size=len(NAMES), unique=True)


def person(pid):
    return Person(pid, pid.title(), f"chat-{pid}", f"@{pid}")


@st.composite
def trips(draw, min_expenses=0, max_expenses=12, refunds=True):
    """A trip with 2-8 members and random expenses: equal, exact or percentage splits, some refunded."""
    members = draw(st.lists(st.sampled_from(NAMES), min_size=2, max_size=len(NAMES), unique=True))
    trip = Trip(1, "Tech@NYU retreat")
    for pid in members:
        trip.add_member(person(pid))
    ids = count(1)
    for _ in range(draw(st.integers(min_expenses, max_expenses))):
        payer = trip.get_member(draw(st.sampled_from(members)))
        amount = draw(st.integers(1, 200_000))
        e = Expense(f"e{next(ids)}", payer, amount, "thing", draw(st.sampled_from(SPENDING)))
        in_split = draw(st.lists(st.sampled_from(members), min_size=1, max_size=len(members), unique=True))
        kind = draw(st.sampled_from(["equal", "exact", "percent"]))
        if kind == "equal":
            e.splits = e.split_equal(in_split)
        elif kind == "exact":
            weights = {pid: draw(st.integers(1, 100)) for pid in in_split}
            e.splits = e.split_custom(split_proportional(amount, weights))
        else:
            weights = {pid: draw(st.integers(1, 100)) for pid in in_split}
            total = sum(weights.values())
            parts = {pid: Fraction(100 * w, total) for pid, w in weights.items()}
            # percentages written out as decimals, the way a person would type them, made to sum to exactly 100
            rounded = {pid: round(float(p), 2) for pid, p in parts.items()}
            last = sorted(rounded)[-1]
            rounded[last] = round(100 - sum(v for k, v in rounded.items() if k != last), 2)
            if rounded[last] < 0:
                continue
            e.splits = e.split_percentage(rounded)
        trip.add_expense(e)
        if refunds and draw(st.booleans()) and draw(st.booleans()):
            e.add_refund(f"r{next(ids)}", draw(st.integers(1, amount)))
    return trip


# ---------------------------------------------------------------------------- one expense

@EXAMPLES
@given(amount=amounts, payer=st.sampled_from(NAMES), in_split=people_ids)
def test_equal_split_sums_to_zero_and_shares_differ_by_at_most_a_cent(amount, payer, in_split):
    e = Expense("e1", person(payer), amount, "dinner", Category.FOOD)
    splits = e.split_equal(in_split)
    assert sum(splits.values()) == 0
    e.splits = splits
    shares = [e.original_share_of(pid) for pid in in_split]
    assert sum(shares) == amount
    assert max(shares) - min(shares) <= 1


@EXAMPLES
@given(amount=amounts, payer=st.sampled_from(NAMES), in_split=people_ids, data=st.data())
def test_equal_split_doesnt_depend_on_the_order_people_are_named(amount, payer, in_split, data):
    shuffled = data.draw(st.permutations(in_split))
    a = Expense("e1", person(payer), amount, "gas", Category.TRANSPORT).split_equal(in_split)
    b = Expense("e1", person(payer), amount, "gas", Category.TRANSPORT).split_equal(list(shuffled))
    assert a == b


@EXAMPLES
@given(amount=amounts, weights=st.dictionaries(st.sampled_from(NAMES), st.integers(1, 1000), min_size=1))
def test_proportional_split_never_loses_a_cent_and_stays_within_a_cent_of_exact(amount, weights):
    shares = split_proportional(amount, weights)
    assert sum(shares.values()) == amount
    total = sum(weights.values())
    for pid, w in weights.items():
        assert shares[pid] >= 0
        assert abs(shares[pid] - Fraction(amount * w, total)) < 1


@EXAMPLES
@given(amount=st.integers(1, 500_000), payer=st.sampled_from(NAMES), in_split=people_ids)
def test_a_full_refund_brings_every_share_to_zero(amount, payer, in_split):
    e = Expense("e1", person(payer), amount, "kayaks", Category.ACTIVITIES)
    e.splits = e.split_equal(in_split)
    e.add_refund("r1", amount)
    assert all(e.share_of(pid) == 0 for pid in set(in_split) | {payer})
    assert e.net_changes() == {}


# ---------------------------------------------------------------------------- whole trips

@EXAMPLES
@given(trip=trips())
def test_balances_always_sum_to_zero(trip):
    assert sum(trip.balances().values()) == 0


@EXAMPLES
@given(trip=trips())
def test_settle_up_clears_every_balance_in_at_most_n_minus_1_payments(trip):
    balances = trip.balances()
    plan = trip.settlement_plan()
    after = dict(balances)
    for debtor, creditor, cents in plan:
        assert cents > 0 and debtor != creditor
        assert balances[debtor] < 0 < balances[creditor]  # only people who owe pay; only people owed receive
        after[debtor] += cents
        after[creditor] -= cents
    assert all(v == 0 for v in after.values())
    people_with_a_balance = sum(1 for v in balances.values() if v)
    assert len(plan) <= max(people_with_a_balance - 1, 0)


@EXAMPLES
@given(trip=trips())
def test_recording_the_settle_up_payments_leaves_nothing_owed(trip):
    for i, (debtor, creditor, cents) in enumerate(trip.settlement_plan()):
        trip.record_settlement(debtor, creditor, cents, f"pay{i}")
    assert all(v == 0 for v in trip.balances().values())
    assert trip.settlement_plan() == []


@EXAMPLES
@given(trip=trips())
def test_paybacks_never_count_toward_anyones_budget(trip):
    before = {(m.id, c): spent(m.id, c, trip.expenses) for m in trip.members for c in SPENDING}
    for i, (debtor, creditor, cents) in enumerate(trip.settlement_plan()):
        trip.record_settlement(debtor, creditor, cents, f"pay{i}")
    after = {(m.id, c): spent(m.id, c, trip.expenses) for m in trip.members for c in SPENDING}
    assert before == after


@EXAMPLES
@given(trip=trips())
def test_everyones_spending_adds_up_to_what_was_spent(trip):
    # Each person's shares, after refunds, add up to the total spent in each category.
    for c in SPENDING:
        total = sum(e.amount_cents - e.refunded_cents() for e in trip.expenses if e.category == c)
        assert sum(spent(m.id, c, trip.expenses) for m in trip.members) == total


@EXAMPLES
@given(members=st.lists(st.sampled_from(NAMES), min_size=2, unique=True), data=st.data())
def test_opted_out_people_are_left_out_unless_they_said_yes(members, data):
    trip = Trip(1, "Tech@NYU retreat")
    for pid in members:
        trip.add_member(person(pid))
    out = data.draw(st.lists(st.sampled_from(members), unique=True, max_size=len(members) - 1))
    for pid in out:
        trip.set_opt_out(pid, Category.DRINKS)
    overrides = data.draw(st.lists(st.sampled_from(members), unique=True))
    result = trip.split_people(members, Category.DRINKS, overrides=overrides)
    included = result[0] if isinstance(result, tuple) else result
    for pid in out:
        assert (pid in included) == (pid in overrides)
    # opting out of drinks never touches other categories
    food = trip.split_people(members, Category.FOOD)
    assert set(food[0] if isinstance(food, tuple) else food) == set(members)
