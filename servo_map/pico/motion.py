# ============================================================
#  MOTION: keeps track of where ONE continuous servo is
# ============================================================
# A continuous servo can't tell us its position. So we GUESS it:
#     position = speed x time
# We know how many seconds a full trip takes (from calibrate.py),
# so running for 1 second of a 6 second trip is 1/6 of the way.

class Mover:
    def __init__(self, up_s, down_s, min_move=30):
        self.up_s = up_s            # seconds, bottom -> hard stop at the top
        self.down_s = down_s        # seconds, hard stop at the top -> bottom
        self.min_move = min_move    # ignore moves smaller than this (out of 1000)
        self.pos = None             # unknown until homed
        self.target = None
        self.dir = 0                # +1 up, -1 down, 0 stopped
        self.moves = 0              # moves since the last homing

    # Call this when it is pressed against the hard stop at the top.
    def homed(self):
        self.pos = 1000.0
        self.dir = 0
        self.moves = 0

    def set_target(self, target):
        self.target = max(0, min(1000, target))

    # Call this many times a second. Returns the direction to drive.
    def tick(self, dt):
        if self.pos is None or self.target is None:
            return 0

        if self.dir > 0:
            self.pos += 1000 * dt / self.up_s
        elif self.dir < 0:
            self.pos -= 1000 * dt / self.down_s

        error = self.target - self.pos
        if self.dir == 0:
            # Small moves are skipped until they add up to a real one.
            if abs(error) >= self.min_move:
                self.dir = 1 if error > 0 else -1
                self.moves += 1
        elif self.dir * error <= 0:
            self.dir = 0            # reached it (or passed it)
        return self.dir
