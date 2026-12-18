"""Offline book-key audit. No DB, network, publication or legal approval."""
import hashlib
import json
import sys
from pathlib import Path

PINS = {
    "answer_text_review.json": "af2d5e2b765cae1d438527e48e2bf3da1bf6afe8df27a26c289c3e1b355a9f60",
    "audit_manifest.json": "39e2e2da8949c12166dd3d45b3df6fb9af5a6f0caa4e09088eee1da693294823",
    "diff.json": "aca4b2e048394991d389bfd8dbf8ad8a0674f35e7540b1a02d6f7aa0f2dbe6c6",
    "drafts.json": "910f1554df112dec1285b33ab02c71f7193a4830b36161bb3a4ae70df7652594",
    "manual_review.json": "59426dddc23a0625ae69fe0d6ab59aa11659983d788acd8642fc792037301dc1",
    "visual.json": "f9e3f99f7984c0d293454f9d36e231b149abba2d2192a38475dbb5c51cad122f"
}
ABC = "ABCDE"


def check(ok, message):
    if not ok:
        raise ValueError(str(message))


def verify(path, digest):
    raw = path.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == digest, path)
    return raw


def inputs(root):
    return {name[:-5]: json.loads(verify(root/'private'/name, sha))
            for name, sha in PINS.items()}


def index(rows, size, key='id'):
    result = {r[key]: r for r in rows}
    check(len(rows) == len(result) == size, key)
    return result


def core(q):
    return {k: q[k] for k in ('stem', 'choices', 'correct')}


def letter(q):
    j = q['correct']
    check(len(q['choices']) == 5 and type(j) is int and 0 <= j < 5, 'options')
    return ABC[j]


def full_draft(old, draft, diff):
    check(old['id'] == draft['id'] == diff['id'] == 5368, 'identity')
    check(diff['uid'] == draft['uid'] == 'anayasa-82-46', 'source')
    for side, q, size in [('before', old, 5), ('after', draft, 4)]:
        parts = diff['structure'][side]
        check(len(parts['items']) == size and
              ''.join(parts['items']) + parts['question'] == q['stem'], side)
        values = dict(zip(ABC, q['choices']), stem=q['stem'], correct=q['correct'])
        check(all(diff['fields'][k][side] == v for k, v in values.items()), side)
    check(letter(old) == 'B' and letter(draft) == 'A' and
          old['choices'][1] == draft['choices'][0], 'shift')
    return dict(id=5368, uid=draft['uid'], before=core(old), after=core(draft),
                diff=diff, operation='REPLACE_WHOLE_QUESTION_OFFLINE',
                previous_legal_review_valid=False, publish_ready=False,
                status='NEEDS_MANUAL_REVIEW')


def audit(root, data):
    records = index(data['audit_manifest']['records'], 1014, 'question_id')
    excluded = [i for i, r in records.items() if r['source_type'] == 'uyarlanmis']
    bank = {i:r for i,r in records.items() if r['source_type'] == 'cikmis'}
    check(len(bank) == 861 and len(excluded) == 153, 'scope')
    visual = index(data['visual'], 97)
    drafts = index(data['drafts'], 115)
    review = index(data['manual_review'], 272)
    changes = index(data['answer_text_review'], 16)
    diffs = index(data['diff'], 141)
    rows, offline, changed = [], [], []
    for i, r in bank.items():
        e = r['evidence']
        old, key = e['snapshot'], e['audit148']
        check(i == old['id'] == key['id'] and not r['publish_ready'], i)
        check(letter(old) == key['selected'], i)
        first = e['draft147'] or old
        q = drafts.get(i, first)
        check(q['id'] == first['id'] == i and letter(q) == letter(first) == letter(old), i)
        if i == 5368:
            q = e['special148']
            special = full_draft(old, q, diffs[i])
        flag = key['key_check']
        v = visual.get(i)
        check(bool(v) == bool(flag != 'single' or e['selected_review'] or
                              i in changes or i in (5362,5655)), i)
        book = key['book']
        check(letter(q) == book, i)
        if v:
            check(v['uid'] == key['uid'] and v['letter'] == book, i)
            images = v['images']
            for pic in images:
                verify(root/'proof'/pic['file'], pic['sha256'])
            check(any(pic['kind']=='key' for pic in images), i)
            if flag in ('unresolved','conflict'):
                check(images[0]['kind']=='start' and images[0]['page']==old['p']
                      and images[0]['page']<=images[1]['page'], i)
            if flag == 'repeated':
                check(len(key['hits']) == 2 and all(h[0]==book for h in key['hits']), i)
        j = old['correct']
        if e['selected_review'] or i in changes:
            check(old['choices'][j] != q['choices'][j], i)
            if i in changes:
                check(changes[i]['field']==book and changes[i]['after']==q['choices'][j], i)
            changed.append(dict(id=i, phase='14.10' if i in changes else '14.7',
                                before=old['choices'][j], after=q['choices'][j],
                                index=j, book=book, publish_ready=False))
        text_open = review.get(i, {}).get('text_open', False) and i != 5368
        reason = {5362:'B seçeneğinde Milli / Millî yazım farkı. Kayıt korundu.',
                  5655:'D sonunda fazladan ç ve E içinde nokta var. Baskı incelemesi sürüyor.',
                  5368:'Dört öncüllü tam taslakta A. Eski beş öncüllü kayıt karantinada.',
                  6085:'Kutudaki ikinci A, ek soruya ait. Yalnız ilk A kullanıldı.',
                  6110:'Çözüm içindeki 6) liste maddesi soru sınırı olarak alınmadı.',
                  6327:'Bölünmüş cevap satırı birleştirildi. Sonraki sorunun C satırı dışarıda.'}.get(i,'')
        if flag=='repeated' and not reason:
            reason = ('Aynı satırda iki ifade.' if len(images)==1 else 'İki satırda aynı cevap.')
        row = dict(id=i, uid=key['uid'], category=r['category'], source_type='cikmis',
                   previous_ready=r['previous_ready'], prior=flag, parsed=key['status'],
                   evidence='VISUAL_1411' if v else 'CARRIED_148',
                   snapshot=letter(old), book=book, offline=letter(q),
                   answer_key_status='FULL_DRAFT_ONLY' if i==5368 else 'MATCH',
                   selected=q['choices'][q['correct']], note=reason,
                   text_open=text_open, needs_legal_check=True,
                   duplicate_status=r['duplicate_status'], publish_ready=False,
                   status='NEEDS_MANUAL_REVIEW')
        rows.append(row)
        offline.append(dict(id=i, uid=key['uid'], **core(q), publish_ready=False,
                            status='NEEDS_MANUAL_REVIEW', previous_legal_review_valid=False))
    opened = [x for x in rows if x['prior'] in ('unresolved','conflict')]
    repeats = [x for x in rows if x['prior']=='repeated']
    legacy = [x for x in rows if x['previous_ready']]
    check([len(opened),len(repeats),len(legacy),len(changed)]==[32,14,209,51], 'groups')
    check(sum(x['text_open'] for x in rows)==55, 'text')
    return dict(open32=opened, repeated14=repeats, previous209=legacy, changed51=changed,
                special5368=special, manual_review=rows, offline861=offline,
                excluded153=excluded, text_pending=[r for r in rows if r['text_open']])


def run(root):
    result = audit(root, inputs(root))
    out = root/'result'
    out.mkdir(exist_ok=True)
    for name, records in result.items():
        (out/(name+'.json')).write_text(json.dumps(records, ensure_ascii=False, indent=2),
                                       encoding='utf8')
    print({k:len(v) for k,v in result.items() if isinstance(v,list)})


if __name__ == '__main__':
    run(Path(sys.argv[1]))
