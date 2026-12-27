from math import hypot


class LineCounter:
    """Net count of birds crossing a line: near to far is +1, far to near is -1.

    A bird that comes back and goes forward again nets 1, even if the tracker
    gave it a new ID in between, as long as each crossing itself is seen.
    """

    # ponytail: the line is treated as endless; birds going around its ends still
    # count. Limit it to the drawn segment if the camera ever sees past the boards.
    def __init__(self, a, b, far, margin):
        (ax, ay), (bx, by) = a, b
        length = hypot(bx - ax, by - ay)
        if length == 0:
            raise ValueError("The two ends of the line are the same point.")
        self._a = a
        self._normal = ((ay - by) / length, (bx - ax) / length)
        side = self._distance(far)
        if side == 0:
            raise ValueError("The far-side point is on the line; pick one beyond it.")
        if side < 0:
            self._normal = (-self._normal[0], -self._normal[1])
        self._margin = margin
        self._was_far = {}  # bird ID -> last side it was clearly on
        self.forward = 0
        self.backward = 0

    def _distance(self, p):
        """Pixels from the line; positive on the far side."""
        return (p[0] - self._a[0]) * self._normal[0] + (p[1] - self._a[1]) * self._normal[1]

    @property
    def total(self):
        return self.forward - self.backward

    def update(self, positions):
        for bird, point in positions.items():
            d = self._distance(point)
            if abs(d) <= self._margin:
                continue  # on the line: wait until it is clearly on one side
            is_far = d > 0
            if self._was_far.get(bird, is_far) != is_far:
                if is_far:
                    self.forward += 1
                else:
                    self.backward += 1
            self._was_far[bird] = is_far
        return self.total
