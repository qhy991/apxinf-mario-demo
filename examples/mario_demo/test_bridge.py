"""Run with the example interpreter: python -m unittest discover -s examples/mario_demo -p 'test_bridge.py'."""
import io
import os
import unittest
from unittest.mock import patch
from PIL import Image
from bridge import MarioGame, annotate, crop_rect, moves_from_env, tile_address


class MoveConfigTests(unittest.TestCase):
    def test_defaults_keep_recorded_episode_口径(self):
        with patch.dict(os.environ, {}, clear=False):
            for name in ('MARIO_RUN_FRAMES', 'MARIO_JUMP_FRAMES', 'MARIO_JUMP_TAIL_FRAMES'):
                os.environ.pop(name, None)
            moves = moves_from_env()
        self.assertEqual(moves['run'], [0x82] * 6)
        self.assertEqual(moves['jump'], [0x82] + [0x83] * 22 + [0x82] * 4)

    def test_env_overrides_frame_counts(self):
        env = {'MARIO_RUN_FRAMES': '3', 'MARIO_JUMP_FRAMES': '10', 'MARIO_JUMP_TAIL_FRAMES': '2'}
        with patch.dict(os.environ, env):
            moves = moves_from_env()
        self.assertEqual(moves['run'], [0x82] * 3)
        self.assertEqual(moves['jump'], [0x82] + [0x83] * 10 + [0x82] * 2)

    def test_invalid_frame_counts_are_rejected(self):
        for env in ({'MARIO_RUN_FRAMES': '0'}, {'MARIO_RUN_FRAMES': '-1'},
                    {'MARIO_RUN_FRAMES': 'many'}, {'MARIO_JUMP_FRAMES': '0'},
                    {'MARIO_JUMP_TAIL_FRAMES': '0'}):
            with patch.dict(os.environ, env):
                with self.assertRaises(ValueError):
                    moves_from_env()


class GeometryTests(unittest.TestCase):
    def test_crops_and_edges(self):
        self.assertEqual(crop_rect(40, 176, 'enemy'), [56, 160, 64, 80])
        self.assertEqual(crop_rect(40, 176, 'obstacle'), [56, 160, 64, 48])
        self.assertEqual(crop_rect(40, 176, 'gap'), [56, 176, 96, 64])
        self.assertEqual(crop_rect(255, 230, 'gap'), [160, 176, 96, 64])

    def test_alternating_pages_and_row_origin(self):
        self.assertEqual(tile_address(0, 0), 0x500)
        self.assertEqual(tile_address(255, 12), 0x5CF)
        self.assertEqual(tile_address(256, 0), 0x5D0)
        self.assertEqual(tile_address(511, 12), 0x69F)
        self.assertEqual(tile_address(512, 0), 0x500)

    def test_hidden_blocks_and_coins_are_not_obstacles(self):
        ram = bytearray(2048)
        rects = {name: [32, 32, 16, 16] for name in ('enemy', 'obstacle', 'gap')}
        for tile in (0x5F, 0x60, 0xC2, 0xC3, 0):
            ram[tile_address(32, 0)] = tile
            self.assertFalse(annotate(ram, rects)['obstacle'][0])
        for tile in (0x10, 0x14, 0x51, 0x61, 0xC0, 0xC4):
            ram[tile_address(32, 0)] = tile
            self.assertTrue(annotate(ram, rects)['obstacle'][0])
        self.assertFalse(annotate(ram, rects)['gap'][0])

    def test_gap_is_missing_floor_not_empty_sky(self):
        ram = bytearray(2048)
        rects = {name: [32, 176, 16, 64] for name in ('enemy', 'obstacle', 'gap')}
        ram[tile_address(32, 11)] = 0x54
        ram[tile_address(32, 12)] = 0x54
        self.assertFalse(annotate(ram, rects)['gap'][0])
        ram[tile_address(32, 11)] = 0
        ram[tile_address(32, 12)] = 0
        self.assertTrue(annotate(ram, rects)['gap'][0])


class EmulatorTests(unittest.TestCase):
    def test_real_crops_and_reset_replay(self):
        game = MarioGame()
        try:
            initial = game.observe()
            for crop in initial['crops'].values():
                image = Image.open(io.BytesIO(crop['png']))
                self.assertTrue(all(280 <= side <= 1568 for side in image.size))
                self.assertEqual(image.format, 'PNG')
            sequence = ['run'] * 15
            first = None
            for action in sequence:
                first = game.advance(action)
            self.assertTrue(first['crops']['enemy']['label'])
            game.reset()
            for action in sequence:
                second = game.advance(action)
            self.assertEqual(first['meta'], second['meta'])
            self.assertEqual(first['frame'], second['frame'])
        finally:
            game.close()


if __name__ == '__main__':
    unittest.main()
