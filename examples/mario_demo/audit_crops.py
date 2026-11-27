"""Check four fixed RAM-trajectory frames, covering each positive crop and a negative frame."""
import argparse
import json
from pathlib import Path
from backend import make_backend
from evaluate import summarize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    frames = sorted(args.reference.glob('step-*/annotation.json'))
    selected, covered = [], set()
    for path in frames:
        annotation = json.loads(path.read_text())
        positive = {k for k, c in annotation['crops'].items() if c['label'] is True}
        if not selected or positive - covered:
            selected.append((path, annotation))
            covered |= positive
        if len(covered) == 3:
            break
    if covered != {'enemy', 'obstacle', 'gap'}:
        parser.error('Reference must contain positive enemy, obstacle, and gap crops.')
    args.out.mkdir(parents=True, exist_ok=False)
    client, rows = make_backend(), []
    for path, annotation in selected:
        crops = {k: {'png': (path.parent/(k+'.png')).read_bytes()} for k in annotation['crops']}
        result = client.decide(crops, tag=args.out.name)
        rows.append(dict(source=str(path.resolve()), labels={k: c['label'] for k,c in annotation['crops'].items()},
                         probabilities=result['probabilities'], latency_ms=result['latency_ms'],
                         input_tokens=result['usage']['input_tokens'], output_tokens=result['usage']['output_tokens'],
                         cost_usd=result['cost_usd'], attempts=result['attempts']))
        (args.out/'results.json').write_text(json.dumps(rows, indent=2)+'\n')
        print(path.parent.name, rows[-1]['labels'], rows[-1]['probabilities'], flush=True)
    metrics = summarize(rows, dict(flag=False, done=False, death_cause=None, x=0, frames=0), 'frame_audit', 0)
    metrics = {k: metrics[k] for k in ('confusion','input_tokens','output_tokens','cost_usd','http_attempts','latency_ms')}
    metrics['note'] = 'Coverage-selected frames from the RAM-policy trajectory; not another gameplay episode or an unbiased test set.'
    (args.out/'summary.json').write_text(json.dumps(metrics, indent=2)+'\n')
    print(json.dumps(metrics, indent=2))


if __name__ == '__main__':
    main()
