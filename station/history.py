"""Append-only local historian with a queryable board genealogy."""
from contextlib import closing
from pathlib import Path
import json
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT/'.cache/station.sqlite'
ARCHIVE = ROOT/'evidence/trace/cell.jsonl'

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs(
 run TEXT PRIMARY KEY, scenario TEXT NOT NULL, engine TEXT NOT NULL, job INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS samples(
 run TEXT REFERENCES runs, n INTEGER, ms INTEGER, step INTEGER, frame INTEGER,
 state INTEGER, alarm INTEGER, sensors INTEGER, motion INTEGER,
 expected INTEGER, observed INTEGER, verdict INTEGER, reason INTEGER,
 passed INTEGER, reviewed INTEGER, collected_pass INTEGER, collected_review INTEGER,
 hold_ms INTEGER, strokes INTEGER, raw TEXT NOT NULL, PRIMARY KEY(run,n));
CREATE TABLE IF NOT EXISTS events(
 run TEXT REFERENCES runs, serial INTEGER, scan INTEGER, kind INTEGER,
 expected INTEGER, observed INTEGER, PRIMARY KEY(run,serial));
CREATE VIEW IF NOT EXISTS boards AS
 WITH flow AS (
   SELECT *,passed-lag(passed,1,0) OVER w AS pass_edge,
          reviewed-lag(reviewed,1,0) OVER w AS review_edge
   FROM samples WINDOW w AS (PARTITION BY run ORDER BY n))
 SELECT run,expected,MAX(observed) AS observed,MAX(verdict) AS verdict,
 MIN(CASE WHEN state=2 THEN ms END) AS gate_ms,
 MIN(CASE WHEN motion&4 THEN ms END) AS command_ms,
 MIN(CASE WHEN motion&4 THEN CASE WHEN motion&2 THEN 'Review' ELSE 'Pass' END END) AS command,
 MIN(CASE WHEN pass_edge=1 OR review_edge=1 THEN ms END) AS exit_ms,
 MIN(CASE WHEN pass_edge=1 THEN 'Pass' WHEN review_edge=1 THEN 'Review' END) AS confirmed,
 MAX(hold_ms) AS hold_ms,MAX(alarm) AS alarm, MAX(CASE WHEN motion&4 THEN reason END) AS reason
 FROM flow WHERE expected>0 GROUP BY run,expected;
"""

def connect(path=DB):
    path.parent.mkdir(exist_ok=True, parents=True)
    db=sqlite3.connect(path)
    db.execute('PRAGMA foreign_keys=ON')
    db.execute('PRAGMA journal_mode=WAL')
    db.executescript(SCHEMA)
    return db


def append(db, rec):
    r=rec
    run=r['run']
    row=(run,r['scenario'],r['engine'],r['job'])
    with db:
        db.execute('INSERT OR IGNORE INTO runs VALUES (?,?,?,?)',row)
        if db.execute('SELECT * FROM runs WHERE run=?',(run,)).fetchone()!=row:
            raise ValueError('Run identifier reused')
        if 'events' in r:
            for e in r['events']:
                db.execute('INSERT OR IGNORE INTO events VALUES (?,?,?,?,?,?)',(run,*e))
                if db.execute('SELECT * FROM events WHERE run=? AND serial=?',(run,e[0])).fetchone()!=(run,*e):
                    raise ValueError('Conflicting event')
            return
        q=r['q']
        if len(q)!=10 or q[1]!=21578 or q[3]>>8:
            raise ValueError('Not a running trace image')
        raw=json.dumps(r,sort_keys=True,separators=(',',':'))
        sample=(run,r['n'],r['ms'],r['step'],q[2],q[4]&7,(q[4]>>3)&31,r['hr'][0],q[0]&15,
                q[5]&255,q[5]>>8,q[6]>>8 if q[6]&255==q[5]&255 else 0,q[7]>>9,
                q[9]&15,(q[9]>>4)&15,*r['bins'],q[8],(q[0]>>8)&15,raw)
        db.execute('INSERT OR IGNORE INTO samples VALUES ('+','.join('?'*len(sample))+')',sample)
        if db.execute('SELECT raw FROM samples WHERE run=? AND n=?',sample[:2]).fetchone()[0]!=raw:
            raise ValueError('Conflicting sample')


def restore(path=DB, archive=ARCHIVE):
    with closing(connect(path)) as db, archive.open() as f:
        for line in f:
            append(db,json.loads(line))


def snapshot(path=DB):
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory=sqlite3.Row
        db.execute('BEGIN')
        def rows(sql):return [dict(r) for r in db.execute(sql)]
        return dict(runs=rows('SELECT r.*,s.ms,s.state,s.alarm,s.passed,s.reviewed,s.strokes,s.frame,s.collected_pass,s.collected_review FROM runs r JOIN samples s ON r.run=s.run WHERE s.n=(SELECT MAX(n) FROM samples WHERE run=r.run) ORDER BY r.rowid DESC'),
                    boards=rows('SELECT * FROM boards ORDER BY run,expected'),
                    events=rows('SELECT * FROM events ORDER BY run,rowid'),
                    frozen=rows("SELECT s.run,s.ms,s.step,s.frame,s.motion,s.alarm FROM samples s JOIN runs r ON s.run=r.run WHERE r.scenario='freeze' ORDER BY s.run,s.n"))


if __name__=='__main__':
    restore()
    print(snapshot()['runs'])

