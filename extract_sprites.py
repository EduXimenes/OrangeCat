"""
Extract animation frames from a cat sprite sheet (8x8 grid) into clean,
transparent PNG frames + an animations.json manifest for the desktop pet app.

Two cleanup passes matter here:

1. Alpha remap: each cell's background is a soft, low-alpha vignette (not a
   hard edge), so values are stretched/clipped between ALPHA_LOW/ALPHA_HIGH
   to turn that into a crisp cutout instead of a visible haze.
2. Largest-connected-component keep: adjacent rows in the sheet aren't
   perfectly isolated -- a cell can pick up a disconnected fragment bleeding
   in from the row above/below (showing up as a stray blob of "dirt" floating
   near the top of a frame). Only the largest connected blob of opaque pixels
   per cell is kept; everything else is zeroed out.

Every animation is written onto the SAME fixed canvas size, with its content
bottom-aligned to the same ground row. That matters for two things in the
app: the overlay window never has to resize when switching animations (only
move), and every pose -- sitting, playing, stretching, sleeping -- touches
the ground at the same pixel row instead of some poses floating with a gap.
"""
import json
import os

import numpy as np
from PIL import Image
from scipy import ndimage

GRID_COLS = 8
GRID_ROWS = 8

# Row -> (animation name, loop?)
ROW_INFO = [
    ("idle", True),
    ("walk", True),
    ("run", True),
    ("sit", True),       # stand -> sit transition (also used reversed as stand-up)
    ("presleep", False), # sit -> curl transition into sleep
    ("sleep", True),
    ("play", True),      # paw raise / batting, used for play + click reaction
    ("stretch", False),
]

ALPHA_LOW = 95
ALPHA_HIGH = 215
PAD_X = 6
CONNECTIVITY = ndimage.generate_binary_structure(2, 2)  # 8-connectivity


def clean_alpha(alpha: np.ndarray) -> np.ndarray:
    a = alpha.astype(np.float32)
    a = (a - ALPHA_LOW) / (ALPHA_HIGH - ALPHA_LOW) * 255.0
    return np.clip(a, 0, 255).astype(np.uint8)


def keep_largest_component(cell: np.ndarray) -> np.ndarray:
    """Zero out every blob of opaque pixels except the largest one, to drop
    disconnected bleed-through/dirt fragments from neighboring cells."""
    mask = cell[:, :, 3] > 10
    if not mask.any():
        return cell
    labeled, n = ndimage.label(mask, structure=CONNECTIVITY)
    if n <= 1:
        return cell
    sizes = ndimage.sum(mask, labeled, index=range(1, n + 1))
    largest_label = int(np.argmax(sizes)) + 1
    cell = cell.copy()
    cell[labeled != largest_label, 3] = 0
    return cell


def extract(src: str, out_dir: str):
    os.makedirs(out_dir, exist_ok=True)
    im = Image.open(src).convert("RGBA")
    arr = np.array(im)
    h, w, _ = arr.shape
    cell_w = w // GRID_COLS
    cell_h = h // GRID_ROWS
    print(f"[{src}] Sheet {w}x{h}, cell {cell_w}x{cell_h}")

    # -- pass 1: clean alpha + figure out each animation's own content box ---
    rows_cells = {}
    row_bbox = {}  # name -> (min_x, max_x, bottom_y)
    for row, (name, loop) in enumerate(ROW_INFO):
        y0 = row * cell_h
        y1 = y0 + cell_h
        cells = []
        for col in range(GRID_COLS):
            x0 = col * cell_w
            x1 = x0 + cell_w
            cell = arr[y0:y1, x0:x1, :].copy()
            cell[:, :, 3] = clean_alpha(cell[:, :, 3])
            cell = keep_largest_component(cell)
            cells.append(cell)
        rows_cells[name] = cells

        min_x, max_x, bottom_y = cell_w, 0, 0
        for cell in cells:
            mask = cell[:, :, 3] > 10
            cols_with_content = np.where(mask.any(axis=0))[0]
            rows_with_content = np.where(mask.any(axis=1))[0]
            if len(cols_with_content) == 0:
                continue
            min_x = min(min_x, cols_with_content.min())
            max_x = max(max_x, cols_with_content.max())
            bottom_y = max(bottom_y, rows_with_content.max())

        min_x = max(0, min_x - PAD_X)
        max_x = min(cell_w - 1, max_x + PAD_X)
        if max_x <= min_x:
            min_x, max_x = 0, cell_w - 1
        row_bbox[name] = (min_x, max_x, bottom_y)

    # -- shared canvas: widest animation's trimmed width, full cell height ---
    canvas_w = max(max_x - min_x + 1 for (min_x, max_x, _) in row_bbox.values())
    canvas_h = cell_h
    ground_row = cell_h - 1  # every animation's content bottom lands here
    print(f"Shared canvas {canvas_w}x{canvas_h}, ground_row={ground_row}")

    manifest = {}

    for row, (name, loop) in enumerate(ROW_INFO):
        min_x, max_x, bottom_y = row_bbox[name]
        content_w = max_x - min_x + 1
        x_off = (canvas_w - content_w) // 2       # horizontal centering
        y_off = ground_row - bottom_y             # vertical bottom-alignment

        frame_files = []
        for col, cell in enumerate(rows_cells[name]):
            trimmed = cell[:, min_x:max_x + 1, :]
            canvas = np.zeros((canvas_h, canvas_w, 4), dtype=np.uint8)
            dest_y0 = y_off
            dest_y1 = y_off + cell_h
            src_y0 = 0
            src_y1 = cell_h
            # clip if shifting pushed content above/below the canvas
            if dest_y0 < 0:
                src_y0 = -dest_y0
                dest_y0 = 0
            if dest_y1 > canvas_h:
                src_y1 -= dest_y1 - canvas_h
                dest_y1 = canvas_h
            canvas[dest_y0:dest_y1, x_off:x_off + content_w, :] = trimmed[src_y0:src_y1, :, :]

            out_im = Image.fromarray(canvas, mode="RGBA")
            fname = f"{name}_{col}.png"
            out_im.save(os.path.join(out_dir, fname))
            frame_files.append(fname)

        manifest[name] = {
            "frames": frame_files,
            "width": int(canvas_w),
            "height": int(canvas_h),
            "loop": loop,
        }
        print(f"Row {row} -> '{name}': y_off={y_off}, {len(frame_files)} frames")

    with open(os.path.join(out_dir, "animations.json"), "w") as f:
        json.dump(manifest, f, indent=2)
    print("Wrote", os.path.join(out_dir, "animations.json"))


if __name__ == "__main__":
    extract("sprite-cat.png", os.path.join("frames", "orange"))
    extract("black-cat.png", os.path.join("frames", "black"))
