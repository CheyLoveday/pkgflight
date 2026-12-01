#!/usr/bin/env python3
"""Offline structural validation for PkgFlight *design bundle* (not implementation)."""
from __future__ import annotations
import csv
import hashlib
import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REQUIRED_SECTIONS = [
    '## Objective',
    '## Required implementation',
    '## Acceptance tests — positive',
    '## Mandatory negative / adversarial tests',
    '## Concrete deliverables',
    '## Definition of Done — ticket-specific',
    '## Definition of Done — mandatory for every ticket',
    '## PR handover receipt',
]

def check_tasks() -> tuple[int,int]:
    index=json.loads((ROOT/'task_index.json').read_text())
    tasks=index['tasks']
    ids=[t['id'] for t in tasks]
    assert len(ids)==len(set(ids)), 'duplicate task ID'
    task_by_id={t['id']:t for t in tasks}
    waves={w['id']:i for i,w in enumerate(index['waves'])}
    prev_idx=-1
    for t in tasks:
        assert t['wave'] in waves
        assert waves[t['wave']]>=prev_idx, f"wave order regression: {t['id']}"
        prev_idx=waves[t['wave']]
        f=ROOT/t['path']
        assert f.is_file(), f'missing task file {f}'
        txt=f.read_text()
        assert txt.startswith(f"# {t['id']} —"), f'wrong title: {t["id"]}'
        for h in REQUIRED_SECTIONS:
            assert h in txt, f'{t["id"]}: missing {h}'
        assert txt.count('- [ ]')>=11, f'{t["id"]}: insufficient task checks'
        for dep in t['depends_on']:
            assert dep in task_by_id, f'{t["id"]}: nonexistent dependency {dep}'
            assert ids.index(dep)<ids.index(t['id']), f'{t["id"]}: dependency not earlier'
            assert waves[task_by_id[dep]['wave']]<=waves[t['wave']]
    assert len(tasks)==len(list((ROOT/'tasks').rglob('PF-*.md'))), 'orphan/missing ticket'
    return len(index['waves']),len(tasks)

def check_gates() -> int:
    with (ROOT/'gates.csv').open(newline='') as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==16
    ids=[r['gate_id'] for r in rows]
    assert ids==[f'G{i:02d}' for i in range(16)]
    tasks={t['id'] for t in json.loads((ROOT/'task_index.json').read_text())['tasks']}
    for row in rows:
        assert row['owner_task'] in tasks
        assert row['required_evidence']
    return len(rows)

def check_schemas() -> tuple[int,bool]:
    contracts=list((ROOT/'contracts').glob('*.schema.json'))
    assert len(contracts)==4
    c={p.name:json.loads(p.read_text()) for p in contracts}
    for name,data in c.items():
        assert data.get('$schema')=='https://json-schema.org/draft/2020-12/schema'
        assert data.get('additionalProperties') is False
    config=tomllib.loads((ROOT/'examples/pkgflight.toml').read_text())
    candidate=json.loads((ROOT/'examples/candidate.example.json').read_text())
    publication=json.loads((ROOT/'examples/publication.example.json').read_text())
    subject=candidate['subject']
    raw=json.dumps(subject,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode('utf-8')
    actual='sha256:'+hashlib.sha256(b'pkgflight:candidate:v1\n'+raw).hexdigest()
    assert actual==candidate['candidate_id'], 'example candidate subject ID mismatch'
    assert publication['candidate_id']==candidate['candidate_id']
    try:
        import jsonschema
        from referencing import Registry,Resource
    except ImportError:
        # jsonschema is an optional *bundle validation* dependency.
        assert config['schema_version']=='pkgflight-config/v1'
        assert candidate['schema_version']=='pkgflight-candidate/v1'
        return len(contracts),False
    reg=Registry().with_resources([(v['$id'],Resource.from_contents(v)) for v in c.values()])
    jsonschema.Draft202012Validator(c['pkgflight-config-v1.schema.json'],registry=reg).validate(config)
    jsonschema.Draft202012Validator(c['candidate-v1.schema.json'],registry=reg).validate(candidate)
    jsonschema.Draft202012Validator(c['publication-v1.schema.json'],registry=reg).validate(publication)
    for schema in c.values():
        jsonschema.Draft202012Validator.check_schema(schema)
    return len(contracts),True

def check_links() -> int:
    paths=list(ROOT.rglob('*.md'))
    total=0
    # Validate relative local links only; URLs and in-document anchors are excluded.
    pat=re.compile(r'(?<!!)\[[^\]\n]+\]\(([^)]+)\)')
    for file in paths:
        for link in pat.findall(file.read_text()):
            if link.startswith(('https://','http://','#','mailto:','app://')):
                continue
            dest=(file.parent/link.split('#')[0]).resolve()
            assert dest.is_file(),f'missing markdown target: {file.relative_to(ROOT)} -> {link}'
            total+=1
    return total

def check_integrity() -> int:
    path=ROOT/'bundle_manifest.json'
    if not path.exists():return 0
    record=json.loads(path.read_text())
    assert record['bundle_state']=='design-only'
    expected={e['path']:e['sha256'] for e in record['files']}
    files={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in ROOT.rglob('*') if p.is_file() and p.name != 'bundle_manifest.json'}
    assert files==expected,'bundle manifest does not match files; regenerate after editing'
    return len(files)

if __name__=='__main__':
    waves,tickets=check_tasks()
    gates=check_gates()
    schemas,validated=check_schemas()
    links=check_links()
    checks=check_integrity()
    print(f'OK: {waves} waves, {tickets} tasks, {gates} gates, {schemas} schema files, {links} local links, {checks} hashed files')
    print('JSON schema validation:', 'complete' if validated else 'basic only (install jsonschema for full validation)')
    print('NOT a PkgFlight implementation or release verification')
