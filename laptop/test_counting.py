import pytest

from counting import LineCounter


def run(*frames, a=(100, 0), b=(100, 200), far=(200, 100), margin=10):
    """Vertical line at x=100, far side on the right."""
    c = LineCounter(a, b, far, margin)
    for f in frames:
        c.update(f)
    return c


def path(*xs):
    return [{1: (x, 50)} for x in xs]


def test_forward():
    assert run(*path(50, 95, 150)).total == 1


def test_forward_then_back():
    c = run(*path(50, 150, 50))
    assert (c.forward, c.backward, c.total) == (1, 1, 0)


def test_forward_back_forward():
    assert run(*path(50, 150, 50, 150)).total == 1


def test_jitter_on_the_line_does_not_count():
    assert run(*path(50, 95, 105, 95, 109, 91, 50)).forward == 0


def test_two_birds_in_one_frame():
    assert run({1: (50, 20), 2: (60, 90)}, {1: (150, 20), 2: (160, 90)}).total == 2


def test_first_seen_beyond_the_line_is_not_counted():
    assert run(*path(150, 180)).total == 0


def test_first_seen_beyond_then_comes_back_is_minus_one():
    assert run(*path(150, 50)).total == -1


def test_gap_in_tracking():
    assert run({1: (50, 50)}, {}, {}, {1: (150, 50)}).total == 1


def test_far_side_can_be_on_the_left():
    assert run(*path(150, 50), far=(0, 100)).total == 1


def test_slanted_line():
    c = run({1: (20, 150)}, {1: (150, 20)}, a=(0, 0), b=(200, 200), far=(200, 0))
    assert c.total == 1


@pytest.mark.parametrize("a,b,far", [((5, 5), (5, 5), (9, 9)), ((0, 0), (0, 9), (0, 20))])
def test_bad_line_is_refused(a, b, far):
    with pytest.raises(ValueError):
        LineCounter(a, b, far, 10)
