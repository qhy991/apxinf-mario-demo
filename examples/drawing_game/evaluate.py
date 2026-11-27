"""Run eight labeled raster cases once each; write images and API receipts locally."""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import statistics
import time
from pathlib import Path

from PIL import Image, ImageDraw


def fixtures(directory: Path) -> list[dict]:
    directory.mkdir(parents=True, exist_ok=True)
    cases = []

    def save(name, target, painter, guess, present, score, box=None):
        image = Image.new('RGB', (640, 480), 'white')
        painter(ImageDraw.Draw(image))
        path = directory / f'{name}.png'
        image.save(path)
        cases.append(dict(id=name, image=str(path.resolve()), target=target,
                          expected=dict(guess=guess, present=present, score_level=score,
                                        box=box)))

    def house(d):
        d.polygon([(170, 220), (320, 100), (470, 220)], outline='#272b39', width=7)
        d.rectangle((200, 220, 440, 390), outline='#272b39', width=7)
        d.rectangle((290, 295, 345, 390), outline='#272b39', width=6)
        d.rectangle((225, 255, 265, 300), outline='#272b39', width=5)
        d.rectangle((370, 255, 415, 300), outline='#272b39', width=5)

    def tree(d):
        d.rectangle((290, 245, 350, 400), fill='#8c5b38')
        d.ellipse((190, 100, 450, 300), fill='#287e46')
        d.ellipse((145, 155, 320, 320), fill='#287e46')
        d.ellipse((320, 145, 490, 320), fill='#287e46')

    def fish(d):
        d.ellipse((180, 155, 430, 325), outline='#155b96', width=7)
        d.polygon([(425, 240), (520, 160), (520, 320)], outline='#155b96', width=7)
        d.ellipse((220, 205, 236, 221), fill='#155b96')
        d.arc((247, 180, 300, 300), 280, 80, fill='#155b96', width=5)

    def partial(d):
        d.line([(170, 220), (320, 100), (470, 220)], fill='#272b39', width=7)
        d.line([(200, 220), (200, 390)], fill='#272b39', width=7)

    save('red_rectangle', 'red_rectangle', lambda d: d.rectangle((280, 100, 550, 370), fill='#e33c35'),
         'red_rectangle', True, 3, [280/640, 100/480, 551/640, 371/480])
    save('blue_circle', 'blue_circle', lambda d: d.ellipse((100, 110, 360, 370), fill='#245dc9'),
         'blue_circle', True, 3, [100/640, 110/480, 361/640, 371/480])
    save('house', 'house', house, 'house', True, 3, [167/640, 97/480, 474/640, 394/480])
    save('tree', 'tree', tree, 'tree', True, 3, [145/640, 100/480, 491/640, 401/480])
    save('fish', 'fish', fish, 'fish', True, 3, [177/640, 152/480, 524/640, 329/480])
    save('blank', 'cat', lambda d: None, 'none', False, 0)
    save('absent_cat', 'cat', house, 'house', False, 0)
    save('partial_house', 'house', partial, None, None, 1)
    (directory / 'manifest.json').write_text(json.dumps(cases, indent=2) + '\n')
    return cases


def box_metrics(actual, expected):
    a = [actual[k] for k in ['left', 'top', 'right', 'bottom']]
    x = max(0, min(a[2], expected[2]) - max(a[0], expected[0]))
    y = max(0, min(a[3], expected[3]) - max(a[1], expected[1]))
    intersection = x * y
    union = (a[2]-a[0])*(a[3]-a[1]) + (expected[2]-expected[0])*(expected[3]-expected[1]) - intersection
    return {'iou': intersection/union if union else 0,
            'max_edge_error': max(abs(x-y) for x, y in zip(a, expected))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--generate-only', action='store_true')
    args = parser.parse_args()
    if args.out.exists():
        parser.error('Use a new output directory to preserve earlier results.')
    cases = fixtures(args.out / 'images')
    if args.generate_only:
        print(args.out / 'images/manifest.json')
        return
    from backends import build_questions, make_backend, normalize_image
    backend = make_backend()
    rows = []
    for case in cases:
        image = normalize_image(Path(case['image']).read_bytes())
        questions = build_questions(case['target'])
        row = {**case, 'image_sha256': hashlib.sha256(image).hexdigest(), 'questions': questions}
        started = time.perf_counter()
        try:
            result = backend.decide(image, questions)
            row['result'] = result
            answers, expected = result['answers'], case['expected']
            checks = {}
            if expected['guess'] is not None:
                checks['choice_correct'] = answers['guess']['choice'] == expected['guess']
            if expected['present'] is not None:
                checks['noul_correct'] = (answers['present']['noul'] >= .5) == expected['present']
            levels = answers['completeness']['probabilities']
            predicted_level = int(max(levels, key=levels.get))
            checks['score_level_agreement'] = predicted_level == expected['score_level']
            checks['predicted_score_level'] = predicted_level
            if expected['box'] is not None and 'location' in answers:
                checks.update(box_metrics(answers['location']['box'], expected['box']))
            if expected['present'] is False:
                checks['box_suppressed'] = answers['present']['noul'] < .5
            row['checks'] = checks
        except Exception as error:
            row['error'] = type(error).__name__
        row['wall_ms'] = (time.perf_counter()-started)*1000
        rows.append(row)
        (args.out / 'results.json').write_text(json.dumps(rows, indent=2) + '\n')
        print(case['id'], row.get('checks', row.get('error')), flush=True)
    successful = [r for r in rows if 'result' in r]
    tokens = sum(r['result'].get('usage', {}).get('input_tokens', 0) or 0 for r in successful)
    costs = [r['result'].get('estimated_input_cost_usd') for r in successful]
    estimated_cost = sum(costs) if costs and all(c is not None for c in costs) else None
    summary = {'machine': platform.platform(), 'requests': len(rows), 'successful': len(successful),
               'errors': len(rows)-len(successful), 'input_tokens': tokens,
               'estimated_usd': estimated_cost,
               'score_label_note': 'Completeness labels are author judgments; exact agreement is not objective accuracy.',
               'fixture_note': 'Rendered PNG drawings, not photographs; partial_house has no definitive Choice/Noul label.'}
    if successful:
        timings = [r['wall_ms'] for r in successful]
        summary['wall_ms'] = dict(median=statistics.median(timings), minimum=min(timings), maximum=max(timings))
    for metric in ['choice_correct', 'noul_correct', 'score_level_agreement', 'box_suppressed']:
        values = [r['checks'][metric] for r in rows if metric in r.get('checks', {})]
        summary[metric] = {'correct': sum(values), 'total': len(values)}
    boxes = [r['checks']['iou'] for r in rows if 'iou' in r.get('checks', {})]
    if boxes:
        summary['box_iou'] = {'median': statistics.median(boxes), 'min': min(boxes), 'count': len(boxes),
                              'at_least_half': sum(x >= .5 for x in boxes)}
    (args.out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))
    if summary['errors']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
