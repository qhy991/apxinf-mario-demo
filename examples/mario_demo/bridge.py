"""Local World 1-1 emulator, fixed actions, and frame-aligned RAM annotations.

The crop and action recipes are adapted from FluidUse. See NOTICE and RAM.md.
"""
from __future__ import annotations

import io
import math
import os
from PIL import Image

DEFAULT_CROP_SPECS = {"enemy": (16, 64, -48, 80), "obstacle": (16, 64, -48, 48), "gap": (16, 96, -32, 64)}


def _crop_override(name, default):
    """``MARIO_CROP_<NAME>=dx,width`` lets a tuned run move the enemy/gap window."""
    raw = os.environ.get(f'MARIO_CROP_{name.upper()}')
    if not raw:
        return default
    try:
        dx, width = (int(part) for part in raw.split(','))
    except ValueError:
        raise ValueError(f'MARIO_CROP_{name.upper()} 必须是 "dx,width"：{raw!r}') from None
    return (dx, width, default[2], default[3])


CROP_SPECS = {name: _crop_override(name, spec) for name, spec in DEFAULT_CROP_SPECS.items()}


def _add_union_crop(specs):
    """``MARIO_VISION_MODE=single`` asks all three questions on one wide crop."""
    vision = os.environ.get('MARIO_VISION_MODE', '').strip().lower()
    protocol = os.environ.get('MARIO_CLEF_PROTOCOL', '').strip().lower()
    if vision != 'single' and protocol != 'single':
        return specs
    specs['all'] = (16, 96, -48, 80)   # covers the enemy + obstacle + gap regions
    return specs


CROP_SPECS = _add_union_crop(CROP_SPECS)

# Frames per decision. The defaults are the numbers every recorded episode in
# devlocal/ used, so keep them unless a finer action granularity is wanted.
DEFAULT_RUN_FRAMES = 6
DEFAULT_JUMP_FRAMES = 22
DEFAULT_JUMP_TAIL_FRAMES = 4


def _frame_count(name, default):
    raw = os.environ.get(name)
    if raw is None or raw == '':
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ValueError(f'{name} 必须是整数：{raw!r}') from None
    if value < 1:
        raise ValueError(f'{name} 必须 ≥ 1：{value}')
    return value


def moves_from_env():
    """Build the fixed-move table from the environment.

    ``MARIO_RUN_FRAMES`` (default 6) frames of right-run per decision,
    ``MARIO_JUMP_FRAMES`` (default 22) frames of jump plus
    ``MARIO_JUMP_TAIL_FRAMES`` (default 4) run frames. Setting
    ``MARIO_SHORT_JUMP_FRAMES`` adds a ``jump-short`` move and
    ``MARIO_WAIT_FRAMES`` adds a ``wait`` move, both used by tuned profiles.

    Frame counts trade action granularity against wall time: smaller counts mean
    finer moves but the same distance needs more decisions, and every decision
    costs one 4.5-6 s model call, so a whole episode gets slower.
    """
    run = _frame_count('MARIO_RUN_FRAMES', DEFAULT_RUN_FRAMES)
    jump = _frame_count('MARIO_JUMP_FRAMES', DEFAULT_JUMP_FRAMES)
    tail = _frame_count('MARIO_JUMP_TAIL_FRAMES', DEFAULT_JUMP_TAIL_FRAMES)
    table = {"run": [0x82] * run, "jump": [0x82] + [0x83] * jump + [0x82] * tail}
    short = os.environ.get('MARIO_SHORT_JUMP_FRAMES')
    if short:
        try:
            short_frames, short_tail = (
                int(short), int(os.environ.get('MARIO_SHORT_JUMP_TAIL_FRAMES', '0')))
        except ValueError:
            raise ValueError('MARIO_SHORT_JUMP_FRAMES/TAIL 必须是整数') from None
        if short_frames < 1 or short_tail < 0:
            raise ValueError('MARIO_SHORT_JUMP_FRAMES 必须 ≥ 1、tail ≥ 0')
        table["jump-short"] = [0x82] + [0x83] * short_frames + [0x82] * short_tail
    wait = os.environ.get('MARIO_WAIT_FRAMES')
    if wait:
        try:
            wait_frames = int(wait)
        except ValueError:
            raise ValueError('MARIO_WAIT_FRAMES 必须是整数') from None
        if wait_frames < 1:
            raise ValueError('MARIO_WAIT_FRAMES 必须 ≥ 1')
        table["wait"] = [0x00] * wait_frames
    return table


MOVES = moves_from_env()
VISIBLE_SOLIDS = frozenset(range(0x10, 0x16)) | frozenset(range(0x51, 0x5F)) | {0x61, 0xC0, 0xC1, 0xC4}
ENEMY_TYPES = {0: "green_koopa", 1: "red_koopa", 3: "red_koopa", 6: "goomba"}


def png(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def crop_rect(screen_x: int, screen_y: int, name: str) -> list[int]:
    dx, width, dy, height = CROP_SPECS[name]
    return [min(max(screen_x + dx, 0), 256 - width), min(max(screen_y + 32 + dy, 0), 240 - height), width, height]


def intersects(a, b) -> bool:
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def tile_address(world_x: int, row: int) -> int:
    return (0x500 if (world_x // 256) % 2 == 0 else 0x5D0) + row * 16 + (world_x % 256) // 16


def terrain(ram, rect, scroll):
    cells = []
    first = (scroll + rect[0]) // 16
    last = (scroll + rect[0] + rect[2] - 1) // 16
    for column in range(first, last + 1):
        for row in range(13):
            box = [column * 16 - scroll, row * 16 + 32, 16, 16]
            if intersects(rect, box):
                address = tile_address(column * 16, row)
                cells.append({"rect": box, "world_column": column, "row": row, "address": address, "tile": int(ram[address])})
    return cells


def enemy_sprites(ram):
    enemies = []
    for slot in range(5):
        flag, kind = int(ram[0xF + slot]), int(ram[0x16 + slot])
        if not 0 < flag < 0x80 or kind not in ENEMY_TYPES:
            continue
        offset = int(ram[0x6E5 + slot])
        boxes = []
        for piece in range(6):
            address = 0x200 + ((offset + piece * 4) & 255)
            y, tile, _, x = (int(v) for v in ram[address:address + 4])
            tiles = {0x70, 0x71, 0x72, 0x73, 0xEF} if kind == 6 else set(range(0xA0, 0xAA)) | {0x6D, 0x6E, 0x6F}
            if tile in tiles and y < 239:
                boxes.append([x, y + 1, 8, min(8, 239 - y)])
        enemies.append({"slot": slot, "type": ENEMY_TYPES[kind], "id": kind, "state": int(ram[0x1E + slot]),
                        "world_x": int(ram[0x6E + slot]) * 256 + int(ram[0x87 + slot]),
                        "raw_y": int(ram[0xCF + slot]), "oam_offset": offset, "sprites": boxes})
    return enemies


def annotate(ram, rects):
    scroll = int(ram[0x71A]) * 256 + int(ram[0x71C])
    enemies = enemy_sprites(ram)
    enemy_hits = [enemy for enemy in enemies if any(intersects(rects["enemy"], box) for box in enemy["sprites"])]
    cells = terrain(ram, rects["obstacle"], scroll)
    solids = [cell for cell in cells if cell["tile"] in VISIBLE_SOLIDS]
    ground = terrain(ram, rects["gap"], scroll)
    floor = [cell for cell in ground if cell["row"] == 11]
    openings = [cell for cell in floor if cell["tile"] == 0 and int(ram[tile_address(cell["world_column"] * 16, 12)]) == 0]
    return {
        "enemy": (bool(enemy_hits), {"enemies": enemies, "hits": enemy_hits}),
        "obstacle": (bool(solids), {"cells": cells, "solid_cells": solids, "scroll": scroll}),
        "gap": (bool(openings), {"floor_y": 208, "floor_visible": bool(floor), "floor_cells": floor, "openings": openings, "scroll": scroll}),
    }


class MarioGame:
    """One life on vanilla World 1-1. Nothing is copied from the installed ROM."""

    def __init__(self):
        from gym_super_mario_bros import SuperMarioBrosEnv
        self.env = SuperMarioBrosEnv(rom_mode="vanilla", lost_levels=False, target=(1, 1))
        self.reset()

    def reset(self):
        self.pixels = self.env.reset().copy()
        self.done = False
        self.info = self.env._get_info()
        self.frames = 0
        self.death_cause = None
        return self.observe()

    def observe(self):
        ram = self.env.ram
        screen_x = (int(ram[0x86]) - int(ram[0x71C])) % 256
        screen_y = int(ram[0x3B8])
        rects = {name: crop_rect(screen_x, screen_y, name) for name in CROP_SPECS}
        labels = annotate(ram, rects)
        frame = Image.fromarray(self.pixels)
        crops = {}
        for name, rect in rects.items():
            x, y, w, h = rect
            scale = math.ceil(280 / min(w, h))
            image = frame.crop((x, y, x + w, y + h)).resize((w * scale, h * scale), Image.Resampling.NEAREST)
            # The optional union crop ('all', single-image vision mode) has no RAM label.
            label, evidence = labels.get(name, (None, {}))
            crops[name] = {"png": png(image), "rect": rect, "label": label, "evidence": evidence}
        return {"meta": {"x": int(self.info["x_pos"]), "screen_x": screen_x, "screen_y": screen_y,
                         "on_ground": int(ram[0x1D]) == 0, "done": self.done, "flag": bool(self.info.get("flag_get", False)),
                         "time": int(self.info["time"]), "frames": self.frames, "death_cause": self.death_cause,
                         "score": int(self.info.get("score", 0)), "coins": int(self.info.get("coins", 0))},
                "frame": png(frame), "crops": crops}

    def _step(self, buttons):
        self.pixels, _, self.done, self.info = self.env.step(buttons)
        self.pixels = self.pixels.copy()
        self.frames += 1
        if self.done and not self.info.get("flag_get", False):
            if int(self.info["time"]) == 0:
                self.death_cause = "timeout"
            elif int(self.env.ram[0xB5]) > 1:
                self.death_cause = "pit"
            else:
                self.death_cause = "unknown"

    def advance(self, action: str):
        if action not in MOVES:
            raise ValueError("action must be run or jump")
        for buttons in MOVES[action]:
            if self.done:
                break
            self._step(buttons)
        airborne = 0
        while not self.done and int(self.env.ram[0x1D]) != 0 and airborne < 90:
            self._step(0x82)
            airborne += 1
        return self.observe()

    def close(self):
        self.env.close()
