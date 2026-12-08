# Desktop Cat

A little orange tabby that lives on your screen: it walks, runs, jumps, sits,
stretches, naps on the taskbar, plays, and chases your mouse cursor. It has no
visible window, no taskbar entry, a fully transparent background, stays on
top of every other app, and only intercepts clicks on the cat's actual fur
(so it never gets in the way of your work).

## Running it

First time only — install dependencies:

```
pip install -r requirements.txt
```

The sprite frames are already extracted into `frames/`. If you ever replace
`sprite-cat.png` and want to re-slice it, run `python extract_sprites.py`.

**To start the cat (no console window):** double-click `start_cat.vbs`.

(You can also run `pythonw main.py` directly, or `python main.py` if you want
to see console output/errors while developing.)

**To stop the cat:** right-click the cat itself, or right-click its icon in
the system tray (bottom-right, near the clock — click the `^` arrow to see
hidden icons if needed) and choose **Quit Desktop Cat**.

## Run it automatically on login

Press `Win+R`, type `shell:startup`, hit Enter, and drop a shortcut to
`start_cat.vbs` into that folder. The cat will then start silently every time
you log in to Windows.

## How it behaves

- **Roams freely** along the bottom of your screen (right above the taskbar),
  walking or running between spots, with a preference for hanging out near
  the left/right edges rather than dead center.
- Picks a whole **set of actions** at once (e.g. "stand up, walk to a spot,
  play, sit down" or "nap: curl up, sleep, wake up, stretch") instead of
  swapping between single actions constantly, and takes a good long pause
  (roughly 1-2 minutes) between sets — real cats don't fidget every few
  seconds.
- **Sits, stretches, naps** on the taskbar, waking up on its own after a
  while (or if you click it / move the cursor right next to it).
- **Chases your cursor** every so often when it wanders close, batting at it
  playfully once it catches up.
- **Hops** occasionally while running, just for fun.
- **Left-click it** and it reacts — a little paw swipe/play animation plus a
  tiny speech bubble (or a startled wake-up if it was asleep).
- **Right-click it** to close the program immediately.
- **Drag it** with the mouse (press and hold, then move) to pick it up and
  place it somewhere else; it lands and sits down when you let go.
- Works across multiple monitors — it uses whichever screen's taskbar is
  under it at the time.

## How it's built

- `extract_sprites.py` — one-time script that slices `sprite-cat.png` (an 8x8
  grid of 8-frame animations) into clean, transparent per-frame PNGs in
  `frames/`, plus `frames/animations.json`. Every animation is written onto
  the same fixed canvas size with its content bottom-aligned to the same
  ground row, so every pose touches the floor consistently and the overlay
  window never has to resize when switching animations (only move).
- `sprite_manager.py` — loads/scales/caches those frames as `QPixmap`s, and
  builds a per-frame `QRegion` from the alpha channel for pixel-accurate hit
  testing.
- `behavior.py` — the state machine (idle/walk/run/sit/presleep/sleep/
  wake/stretch/play/hop/chase/dragged/falling) — pure Python, no GUI code.
- `win32_utils.py` — small ctypes helpers: hides the window from the taskbar
  and Alt+Tab, stops it from stealing keyboard focus, and toggles
  `WS_EX_TRANSPARENT` every frame so clicks pass straight through any
  transparent pixel to whatever's underneath, and only land on the cat.
- `cat_overlay.py` — the frameless, translucent, always-on-top `QWidget`
  that ties it all together: repositions itself every frame, runs the
  ~60fps update loop, and handles click/drag input.
- `main.py` — entry point; also sets up the system tray "Quit" icon.
