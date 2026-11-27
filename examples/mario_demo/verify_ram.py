"""Replay the fixed RAM policy and save local frame/label evidence. No API calls."""
import argparse
import io
import json
from pathlib import Path
from PIL import Image, ImageDraw
from bridge import MarioGame


def record(output: Path, limit: int):
    output.mkdir(parents=True, exist_ok=False)
    game = MarioGame()
    seen, trace = set(), []
    try:
        for step in range(limit + 1):
            observation = game.observe()
            crops = observation['crops']
            labels = {name: crop['label'] for name, crop in crops.items()}
            row = {'step': step, 'meta': observation['meta'], 'labels': labels,
                   'evidence': {name: crop['evidence'] for name, crop in crops.items()}}
            trace.append(row)
            capture = ['initial'] if step == 0 else []
            capture += [name for name, label in labels.items() if label and name not in seen]
            if observation['meta']['done']:
                capture += ['terminal']
            for name in capture:
                seen.add(name)
                image = Image.open(io.BytesIO(observation['frame']))
                draw = ImageDraw.Draw(image)
                for kind, crop in crops.items():
                    x, y, w, h = crop['rect']
                    draw.rectangle((x, y, x + w - 1, y + h - 1), outline={'enemy': 'red', 'obstacle': 'yellow', 'gap': 'cyan'}[kind])
                    (output / f'{name}-{kind}.png').write_bytes(crop['png'])
                image.resize((768, 720), Image.Resampling.NEAREST).save(output / f'{name}.png')
                (output / f'{name}.json').write_text(json.dumps(row, indent=2))
            if observation['meta']['done'] or step == limit:
                break
            game.advance('jump' if any(labels.values()) else 'run')
        (output / 'trace.json').write_text(json.dumps(trace, indent=2))
        print(json.dumps(trace[-1]['meta']))
    finally:
        game.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--limit', type=int, default=300)
    args = parser.parse_args()
    record(args.output, args.limit)
