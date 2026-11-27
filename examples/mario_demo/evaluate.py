"""Record one bounded World 1-1 episode. Jev calls share the persistent attempt ledger."""
import argparse
import json
import platform
import statistics
import time
from pathlib import Path

from controller import Session


def save_observation(observation, directory):
    directory.mkdir()
    (directory/'frame.png').write_bytes(observation['frame'])
    annotation = {'meta': observation['meta'], 'crops': {}}
    for name, crop in observation['crops'].items():
        (directory/(name+'.png')).write_bytes(crop['png'])
        annotation['crops'][name] = {k: v for k, v in crop.items() if k != 'png'}
    (directory/'annotation.json').write_text(json.dumps(annotation, indent=2)+'\n')


def summarize(rows, meta, reason, elapsed):
    confusion = {}
    for name in ('enemy', 'obstacle', 'gap'):
        table = dict(tp=0, tn=0, fp=0, fn=0, unknown=0)
        for row in rows:
            if row['probabilities'] is None:
                continue
            label = row['labels'][name]
            if label is None:
                table['unknown'] += 1
                continue
            predicted = row['probabilities'][name] > .5
            table['tp' if predicted and label else 'fp' if predicted else 'fn' if label else 'tn'] += 1
        count = sum(table[k] for k in ('tp', 'tn', 'fp', 'fn'))
        table.update(count=count, accuracy=(table['tp']+table['tn'])/count if count else None)
        confusion[name] = table
    # Jev rows carry HTTP attempts, local clef rows carry worker requests; both
    # are non-zero for the decision policies and zero for run/random/truth.
    times = [row['latency_ms'] for row in rows if row['attempts']]
    return dict(decisions=len(rows), reached_flag=meta['flag'], deaths=int(meta['done'] and not meta['flag']),
                death_cause=meta['death_cause'], x=meta['x'], emulator_frames=meta['frames'],
                end_reason=reason, wall_seconds=elapsed, confusion=confusion,
                input_tokens=sum(r['input_tokens'] for r in rows), output_tokens=sum(r['output_tokens'] for r in rows),
                cost_usd=sum(r['cost_usd'] for r in rows), http_attempts=sum(r['attempts'] for r in rows),
                latency_ms=dict(median=statistics.median(times), minimum=min(times), maximum=max(times)) if times else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--policy', choices=('run', 'random', 'truth', 'jev', 'clef'), required=True)
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--max-decisions', type=int, default=200)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if not 1 <= args.max_decisions <= 200:
        parser.error('Decision count must be between 1 and 200.')
    args.out.mkdir(parents=True, exist_ok=False)
    session = Session(args.policy, args.seed)
    started = time.perf_counter()
    before_usage = session.ledger.stats()
    reason = 'decision_limit'
    try:
        for index in range(args.max_decisions):
            if session.current['meta']['done']:
                reason = 'flag' if session.current['meta']['flag'] else 'death'
                break
            save_observation(session.current, args.out/f'step-{index:03}')
            try:
                session.step(tag=args.out.name)
            except Exception as error:
                reason = 'error'
                (args.out/'error.json').write_text(json.dumps({'type': type(error).__name__, 'message': str(error)})+'\n')
                break
            (args.out/'steps.json').write_text(json.dumps(session.log, indent=2)+'\n')
            row = session.log[-1]
            print(args.policy, row['step'], row['x_before'], row['action'], row['x_after'], row['probabilities'], flush=True)
        if session.current['meta']['done']:
            reason = 'flag' if session.current['meta']['flag'] else 'death'
        save_observation(session.current, args.out/'final')
        summary = summarize(session.log, session.current['meta'], reason, time.perf_counter()-started)
        after_usage = session.ledger.stats()
        summary.update(policy=args.policy, seed=args.seed, level='1-1', machine=platform.platform(),
                       max_decisions=args.max_decisions, api_ledger=str(session.ledger.path),
                       episode_attempts=after_usage['attempts']-before_usage['attempts'], ledger_total=after_usage,
                       precision_note='Confusion matrices compare model answers to the documented frame-aligned RAM predicates.')
        (args.out/'summary.json').write_text(json.dumps(summary, indent=2)+'\n')
        print(json.dumps(summary, indent=2), flush=True)
        if reason == 'error':
            raise SystemExit(1)
    finally:
        session.close()


if __name__ == '__main__':
    main()
