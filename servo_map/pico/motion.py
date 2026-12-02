# ============================================================
#  MOTION: keeps track of where ONE continuous servo is
# ============================================================
# A continuous servo can't tell us its position. So we GUESS it:
#     position = speed x time
# We know how many seconds a full trip takes at full speed (from
# calibrating), so 1 second at full speed of a 6 second trip is 1/6 of
# the way, and 1 second at half speed is 1/12.
#
# Moves are smooth: the speed ramps up at the start and back down at the
# end. The ramps are counted in the position too: while it is speeding
# up or slowing down it is going slower, so it covers less ground.
#
# Speed is taken to grow in step with the pulse: the gentlest pulse
# (start_us) counts as start_us / run_us of full speed, not zero.
#
# Going to the top (1000) is an ordinary move: it stops at 1000 like any
# other position. Only homing (in main.py) pushes past the top into the stop.
#
# cfg is the Pico's settings (run_us, start_us, accel_s, decel_s,
# min_move, up_adj, down_adj). It is read every tick.

TOP = 1000


class Mover:
    def __init__(self, up_s, down_s, cfg):
        self.up_s = up_s            # seconds, bottom -> top at full speed
        self.down_s = down_s        # seconds, top -> bottom at full speed
        self.cfg = cfg
        self.pos = None             # unknown until homed
        self.target = None
        self.speed = 0.0            # how hard it's driving: -1 full down ... 0 ... +1 full up
        self.dir = 0                # direction of the move in progress, 0 = none

    # Call this when it is pressed against the hard stop at the top.
    def homed(self):
        self.pos = float(TOP)
        self.speed = 0.0
        self.dir = 0

    def set_target(self, target):
        self.target = max(0, min(TOP, target))

    # Forget the move in progress (the servo signal was cut).
    def stop(self):
        self.speed = 0.0
        self.dir = 0
        self.target = None

    # How far it goes in one second at full speed, going this way.
    # up_adj / down_adj (in %) fine-tune the calibrated trips: at 95 it
    # counts the trip as 5% shorter, so every move in that direction stops
    # 5% sooner (for a piece that keeps going a bit too far).
    def rate(self, direction):
        if direction > 0:
            trip = self.up_s * self.cfg.get("up_adj", 100) / 100
        else:
            trip = self.down_s * self.cfg.get("down_adj", 100) / 100
        return TOP / trip

    # Part of full speed it really moves at, gentlest pulse included.
    def floor(self):
        return min(1.0, self.cfg["start_us"] / self.cfg["run_us"])

    def real_speed(self, s):
        if s <= 0:
            return 0.0
        f = self.floor()
        return f + (1 - f) * s

    # How far it still travels while slowing from s to stopped.
    def stopping_distance(self, s):
        f = self.floor()
        return self.rate(self.dir) * self.cfg["decel_s"] * (f * s + (1 - f) * s * s / 2)

    # Call this many times a second. Returns how hard to drive, -1 to 1.
    def tick(self, dt):
        if self.pos is None or self.target is None:
            self.speed = 0.0
            self.dir = 0
            return 0.0
        if dt <= 0:
            return self.speed           # no time passed: change nothing

        if self.speed:
            way = 1 if self.speed > 0 else -1
            self.pos += way * self.real_speed(abs(self.speed)) * self.rate(way) * dt

        if self.dir == 0:
            # Small moves are skipped until they add up to a real one.
            if abs(self.target - self.pos) < self.cfg["min_move"]:
                return 0.0
            self.dir = 1 if self.target > self.pos else -1

        ahead = (self.target - self.pos) * self.dir    # distance left (negative = passed it)

        # Speed up, or slow down just in time to stop on the goal.
        s = abs(self.speed)
        if ahead > self.stopping_distance(s):
            a = self.cfg["accel_s"]
            s = 1.0 if a <= 0 else min(1.0, s + dt / a)
        else:
            d = self.cfg["decel_s"]
            s = 0.0 if d <= 0 else max(0.0, s - dt / d)

        if s == 0.0:                                   # this move is finished
            # A guess a hair above the top can't be right: the top stop holds
            # it there. (This only tidies the number; it pushes nothing.)
            if self.pos > TOP:
                self.pos = float(TOP)
            self.speed = 0.0
            self.dir = 0
            return 0.0
        self.speed = s * self.dir
        return self.speed
