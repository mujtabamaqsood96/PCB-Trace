"""Score the connected runs. This is the only module that opens truth.json."""
import json

from .scenarios import CASES, OUT


def audit(path=OUT/'cell.jsonl'):
    truth, trays = (json.loads((OUT/n).read_text()) for n in ('truth.json', 'trays.json'))
    groups = {}
    for line in path.read_text().splitlines():
        r = json.loads(line)
        groups.setdefault(r['scenario'].removeprefix('inspect-'), []).append(r)
    if sorted(groups) != sorted(CASES):
        raise ValueError(('Cases', sorted(groups)))
    boards, stops = [], {}
    for case in CASES:
        *rows, tail = groups[case]
        assert len({r['run'] for r in groups[case]}) == 1 and all(r['n'] == i for i, r in enumerate(rows))
        # The manifest is the tray order, assigned to body IDs in order of appearance.
        manifest = {int(k): v for k, v in tail['manifest'].items()}
        assert [manifest[k] for k in sorted(manifest)] == trays[case][:len(manifest)]
        assert tail['stopped'] and not rows[-1]['q'][0] & 15
        for c in tail['captures']:
            pocket, gate = c['pocket'], 40+c['pocket']
            here = [r for r in rows if r['q'][5] & 255 == gate]
            sent = [r['hr'] for r in rows if r['hr'][3] == pocket]
            if c['code'] is None:
                assert not sent
            else:
                assert len(c['zone']) == 1 and manifest[c['body']] == c['image']
                assert sent == [sent[0]] and sent[0][3:] == [pocket, tail['job'], pocket+256*c['code'], c['label'], gate, tail['job'], tail['job']]
            before = next(r for r in reversed(rows) if r['q'][5] & 255 == gate-1) if pocket > 1 else rows[0]
            gained = [(here[-1]['q'][9] >> s & 15)-(before['q'][9] >> s & 15) for s in (0, 4)]
            route = {(1, 0): 'pass', (0, 1): 'review', (0, 0): 'stopped'}[tuple(gained)]
            assert (route == 'pass') == (c['code'] == 1 and c['label'] == gate)
            body = c['body'] or min(c['zone'])
            t = truth[manifest[body]]
            boards.append(dict(case=case, pocket=pocket, body=body, image=manifest[body], serial=t['serial'],
                               defect=t['defects'][0]['type'] if t['defects'] else '', label=c['label'], code=c['code'],
                               reason=here[-1]['q'][7] >> 9, hold_ms=here[-1]['q'][8], route=route))
        q = rows[-1]['q']
        assert rows[-1]['bins'] == [q[9] & 15, q[9] >> 4 & 15]
        stops[case] = q[4] >> 3 & 31
    passed = [b for b in boards if b['route'] == 'pass']
    totals = dict(cases=len(groups), boards_at_gate=len(boards), passed=len(passed), reviewed=sum(b['route'] == 'review' for b in boards),
                  stopped=sum(b['route'] == 'stopped' for b in boards), wrong_identity_passed=sum(b['serial'] != 40+b['pocket'] for b in passed),
                  defective_at_gate=sum(bool(b['defect']) for b in boards), defective_passed=sum(bool(b['defect']) for b in passed))
    return dict(totals=totals, alarms=stops, boards=boards)


if __name__ == '__main__':
    result = audit()
    for b in result['boards']:
        print(*b.values(), sep='\t')
    print(json.dumps(result['totals']), result['alarms'])
