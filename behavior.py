"""Pure-logic desktop-pet brain: a small state machine that decides what the
cat is doing and where it moves. No Qt/painting here on purpose, so it's easy
to reason about independent of the window plumbing.
"""
import math
import random

# --- states -----------------------------------------------------------
IDLE = "idle"
WALK = "walk"
RUN = "run"
SIT_DOWN = "sit_down"       # stand -> sit (plays 'sit' forward)
STAND_UP = "stand_up"       # sit -> stand (plays 'sit' backward)
PRESLEEP = "presleep"       # sit -> curled (plays 'presleep' forward)
SLEEP = "sleep"
WAKE = "wake"               # curled -> sit (plays 'presleep' backward)
STRETCH = "stretch"
PLAY = "play"
HOP = "hop"
CHASE = "chase"
DRAGGED = "dragged"
FALLING = "falling"

WALK_SPEED = 95.0
RUN_SPEED = 230.0
CHASE_SPEED = 180.0
GRAVITY = 1400.0
HOP_VSPEED = 480.0

# Real cats don't change what they're doing every few seconds -- leave a long,
# lazy pause between action sets, roughly in the 1-2 minute range.
IDLE_WAIT_MIN, IDLE_WAIT_MAX = 55.0, 115.0
# Shorter first wait so the cat isn't a statue right after launch.
FIRST_IDLE_WAIT_MIN, FIRST_IDLE_WAIT_MAX = 8.0, 20.0

# A "set of actions" the cat commits to as a group, instead of picking a new
# single action every time. (state, ...) sequences; STAND_UP/WALK/RUN use
# self.target_x, chosen once before the set starts.
ACTION_SETS = [
    [STAND_UP, WALK, SIT_DOWN],
    [STAND_UP, RUN, SIT_DOWN],
    [STAND_UP, RUN, HOP, SIT_DOWN],
    [STAND_UP, WALK, PLAY, SIT_DOWN],
    [STAND_UP, WALK, STRETCH, SIT_DOWN],
    [PLAY],
    [STRETCH],
    [PRESLEEP, SLEEP, WAKE, STRETCH],
    [PRESLEEP, SLEEP, WAKE, STRETCH],  # listed twice -> naps are reasonably common
]
ACTION_SET_WEIGHTS = [18, 10, 10, 12, 10, 10, 8, 16, 16]

# States whose animation/direction differs from the simple default mapping.
STATE_ANIM_OVERRIDE = {
    STAND_UP: ("sit", True),
    WAKE: ("presleep", True),
}

# animation fps per state (keys match SpriteManager animation names where relevant)
ANIM_FPS = {
    "idle": 5,
    "walk": 11,
    "run": 15,
    "sit": 12,
    "presleep": 9,
    "sleep": 4,
    "play": 9,
    "stretch": 8,
}


def _anim_for(state):
    return {
        IDLE: "idle",
        WALK: "walk",
        RUN: "run",
        SIT_DOWN: "sit",
        STAND_UP: "sit",
        PRESLEEP: "presleep",
        SLEEP: "sleep",
        WAKE: "presleep",
        STRETCH: "stretch",
        PLAY: "play",
        HOP: "run",
        CHASE: "run",
        DRAGGED: "idle",
        FALLING: "run",
    }[state]


class Cat:
    def __init__(self, x, ground_y):
        self.x = x
        self.y = ground_y          # y of the *bottom* (feet) of the sprite
        self.ground_y = ground_y
        self.vy = 0.0
        self.facing_right = True
        self.state = IDLE
        self.anim = "idle"
        self.frame_index = 0
        self._frame_accum = 0.0
        self._state_timer = 0.0
        self.target_x = x
        self.reverse_anim = False   # play current anim's frames backwards
        self._queue = []            # remaining states in the current action set
        self._idle_wait = random.uniform(FIRST_IDLE_WAIT_MIN, FIRST_IDLE_WAIT_MAX)
        self._drag_offset = (0, 0)
        self._curious_cooldown = random.uniform(4, 10)
        self._mew_until = 0.0
        self.mew = False

    # -- helpers ---------------------------------------------------------
    def frame_count(self, sprite_mgr):
        return sprite_mgr.frame_count(self.anim)

    def _enter(self, state, anim=None, reverse=False):
        self.state = state
        self.anim = anim or _anim_for(state)
        self.reverse_anim = reverse
        self.frame_index = 0
        self._frame_accum = 0.0
        self._state_timer = 0.0
        # Any state other than an in-air one is grounded -- this matters when
        # a state is force-interrupted (e.g. a click) while mid-hop, so the
        # cat can't get stuck floating.
        if state not in (HOP, FALLING, DRAGGED):
            self.y = self.ground_y
            self.vy = 0.0
            self._hopping = False

    def _advance_queue(self):
        """Move to the next step of the current action set, or settle back
        into a long idle wait once the set is finished."""
        if self._queue:
            nxt = self._queue.pop(0)
            anim, rev = STATE_ANIM_OVERRIDE.get(nxt, (None, False))
            self._enter(nxt, anim, rev)
        else:
            self._enter(IDLE)
            self._idle_wait = random.uniform(IDLE_WAIT_MIN, IDLE_WAIT_MAX)

    def _pick_edge_biased_x(self, left, right, current_x):
        """Cats love hanging around the edges of a room -- bias target spots
        toward the left/right margins of the screen more often than dead
        center. Always a real trip across a good chunk of the screen though:
        if that lands too close to where the cat already is (e.g. it's
        already camped on that same edge), send it to the far side instead,
        so "running" never looks like a tiny shuffle in place."""
        width = max(1.0, right - left)
        left_zone = (left + 15, left + width * 0.18)
        right_zone = (right - width * 0.18, right - 15)
        if random.random() < 0.65:
            zone = left_zone if random.random() < 0.5 else right_zone
        else:
            zone = (left + width * 0.25, right - width * 0.25)
        target = random.uniform(*zone)

        min_travel = width * 0.25
        if abs(target - current_x) < min_travel:
            target = random.uniform(*right_zone) if current_x < (left + right) / 2 else random.uniform(*left_zone)
        return target

    def on_click(self):
        if self.state in (DRAGGED, FALLING):
            return
        self.mew = True
        self._mew_until = 2.2
        self._queue = []
        if self.state in (SLEEP, PRESLEEP):
            self._enter(WAKE, "presleep", reverse=True)
        else:
            self._enter(PLAY)

    def start_drag(self, grab_x, grab_y):
        self.state = DRAGGED
        self.anim = "idle"
        self.reverse_anim = False
        self.frame_index = 0
        self._frame_accum = 0.0
        self.vy = 0.0
        self._queue = []

    def drag_to(self, x, y):
        self.x = x
        self.y = y

    def end_drag(self):
        self._enter(FALLING)
        self.vy = 0.0

    # -- main tick ---------------------------------------------------------
    def update(self, dt, cursor_x, cursor_y, bounds, sprite_mgr):
        left, right, ground_y = bounds
        self.ground_y = ground_y
        self._state_timer += dt
        if self.mew and self._state_timer > self._mew_until:
            self.mew = False

        if self.state == DRAGGED:
            self._advance_frame(dt, sprite_mgr, loop=True)
            return

        if self.state == FALLING:
            self.vy += GRAVITY * dt
            self.y += self.vy * dt
            if self.y >= ground_y:
                self.y = ground_y
                self.vy = 0.0
                self._queue = [SIT_DOWN]
                self._advance_queue()
            self._advance_frame(dt, sprite_mgr, loop=True)
            return

        # keep cat inside horizontal bounds at all times
        self.x = max(left, min(right, self.x))

        dispatch = {
            IDLE: self._tick_idle,
            WALK: self._tick_move,
            RUN: self._tick_move,
            CHASE: self._tick_chase,
            SIT_DOWN: self._tick_oneshot,
            STAND_UP: self._tick_oneshot,
            PRESLEEP: self._tick_oneshot,
            WAKE: self._tick_oneshot,
            STRETCH: self._tick_oneshot,
            PLAY: self._tick_play,
            SLEEP: self._tick_sleep,
            HOP: self._tick_hop,
        }
        dispatch[self.state](dt, cursor_x, cursor_y, bounds, sprite_mgr)

        # A single step (run/chase speed * dt) can carry x slightly past the
        # bound before the *next* tick's pre-dispatch clamp catches it -- left
        # unclamped here, that shows up as the cat twitching at the very edge
        # of the screen forever while chasing an unreachable off-screen
        # target instead of settling. Clamp again after movement so the
        # position used for rendering this frame is always on-screen.
        self.x = max(left, min(right, self.x))

    # -- per-state behaviors ----------------------------------------------
    def _advance_frame(self, dt, sprite_mgr, loop):
        fps = ANIM_FPS.get(self.anim, 8)
        self._frame_accum += dt
        step = 1.0 / fps
        n = sprite_mgr.frame_count(self.anim)
        finished = False
        while self._frame_accum >= step:
            self._frame_accum -= step
            if self.reverse_anim:
                self.frame_index -= 1
                if self.frame_index < 0:
                    if loop:
                        self.frame_index = n - 1
                    else:
                        self.frame_index = 0
                        finished = True
                        break
            else:
                self.frame_index += 1
                if self.frame_index >= n:
                    if loop:
                        self.frame_index = 0
                    else:
                        self.frame_index = n - 1
                        finished = True
                        break
        return finished

    def _tick_idle(self, dt, cx, cy, bounds, sprite_mgr):
        self._advance_frame(dt, sprite_mgr, loop=True)
        left, right, ground_y = bounds

        # curiosity: cursor nearby -> perk up and consider chasing
        dist = math.hypot(cx - self.x, cy - ground_y)
        self._curious_cooldown -= dt
        if dist < 180 and self._curious_cooldown <= 0 and random.random() < 0.02:
            self._curious_cooldown = random.uniform(10, 18)
            self._enter(CHASE)
            return

        if self._state_timer > self._idle_wait:
            self._start_new_action_set(bounds)

    def _start_new_action_set(self, bounds):
        left, right, ground_y = bounds
        seq = list(random.choices(ACTION_SETS, weights=ACTION_SET_WEIGHTS, k=1)[0])
        if any(s in (WALK, RUN) for s in seq):
            self.target_x = self._pick_edge_biased_x(left, right, self.x)
        self._queue = seq
        self._advance_queue()

    def _tick_move(self, dt, cx, cy, bounds, sprite_mgr):
        self._advance_frame(dt, sprite_mgr, loop=True)
        speed = WALK_SPEED if self.state == WALK else RUN_SPEED
        dx = self.target_x - self.x
        if abs(dx) < 4:
            self._advance_queue()
            return
        self.facing_right = dx > 0
        step = speed * dt
        if abs(dx) < step:
            self.x = self.target_x
        else:
            self.x += step if dx > 0 else -step
        # small chance of a playful hop mid-stride when running
        if self.state == RUN and random.random() < 0.004:
            self._queue.insert(0, RUN)
            self._enter(HOP)

    def _tick_chase(self, dt, cx, cy, bounds, sprite_mgr):
        self._advance_frame(dt, sprite_mgr, loop=True)
        left, right, ground_y = bounds
        tx = max(left + 20, min(right - 20, cx))
        dx = tx - self.x
        self.facing_right = dx > 0 if abs(dx) > 2 else self.facing_right
        if abs(dx) < 26:
            # caught up to the cursor: paw at it playfully for a bit
            self._queue = []
            self._enter(PLAY)
            return
        step = CHASE_SPEED * dt
        self.x += step if dx > 0 else -step
        if self._state_timer > 6.0:
            self._queue = []
            self._enter(SIT_DOWN)

    def _tick_oneshot(self, dt, cx, cy, bounds, sprite_mgr):
        finished = self._advance_frame(dt, sprite_mgr, loop=False)
        if finished:
            self._advance_queue()

    def _tick_play(self, dt, cx, cy, bounds, sprite_mgr):
        self._advance_frame(dt, sprite_mgr, loop=True)
        if self._state_timer > random.uniform(1.4, 2.6):
            self._advance_queue()

    def _tick_sleep(self, dt, cx, cy, bounds, sprite_mgr):
        self._advance_frame(dt, sprite_mgr, loop=True)
        dist = math.hypot(cx - self.x, cy - self.ground_y)
        woken_by_proximity = dist < 60 and random.random() < 0.03
        if self._state_timer > random.uniform(20, 45) or woken_by_proximity:
            # SLEEP is a loop with no natural "finished" signal, so advance
            # the queue ourselves -- its next step is WAKE (queued by
            # _start_new_action_set), which carries its own anim override.
            self._advance_queue()

    def _tick_hop(self, dt, cx, cy, bounds, sprite_mgr):
        self._advance_frame(dt, sprite_mgr, loop=True)
        # simple parabolic hop driven by velocity, independent of ground anchor
        if not getattr(self, "_hopping", False):
            self._hopping = True
            self.vy = -HOP_VSPEED
            self._hop_base_y = self.y
        self.vy += GRAVITY * dt
        self.y += self.vy * dt
        step = RUN_SPEED * dt
        self.x += step if self.facing_right else -step
        if self.y >= self._hop_base_y:
            self.y = self._hop_base_y
            self._hopping = False
            self._advance_queue()
