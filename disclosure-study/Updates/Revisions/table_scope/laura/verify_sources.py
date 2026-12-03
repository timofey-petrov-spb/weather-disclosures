"""Verify the independently selected 2020 table cells against six SEC files."""
import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
from lxml import html

HERE = Path(__file__).resolve().parent

def require(test, message):
    if not test:
        raise ValueError(message)

def visible(element):
    def chunks(node):
        if node.text:
            yield node.text
        for child in node:
            if isinstance(child.tag, str):
                if child.tag.lower() == 'br':
                    yield ' '
                yield from chunks(child)
            if child.tail:
                yield child.tail
    return ' '.join(''.join(chunks(element)).split())

def colrange(table):
    spans, until = {}, {}
    for y, row in enumerate(table.xpath('./tr|./tbody/tr|./thead/tr|./tfoot/tr')):
        x = 0
        for c in row.xpath('./th|./td'):
            if 'display:none' in c.get('style', '').lower().replace(' ', '') or 'hidden' in c.attrib:
                continue
            width, height = int(c.get('colspan','1')), int(c.get('rowspan','1'))
            while any(until.get(x+k,0)>y for k in range(width)):
                x += 1
            spans[c] = set(range(x,x+width))
            for col in spans[c]:
                until[col] = y+height
            x += width
    return spans

def verify(src, proof, archive):
    pairs = json.loads(src.read_bytes())
    documents = json.loads(proof.read_bytes())
    seen = set()
    for pair in pairs:
        dates = []
        for side in ('before','after'):
            inp = pair[side]
            acc = inp['accession']
            require(acc not in seen, 'Duplicate accession '+acc)
            seen.add(acc)
            s = documents[acc]
            meta = s['filing']
            require(meta['url'] == inp['url'] and meta['acceptanceDateTime'] == inp['accepted_at_utc'], 'Metadata mismatch '+acc)
            dt = datetime.fromisoformat(inp['accepted_at_utc'].replace('Z','+00:00'))
            require(dt.utcoffset() is not None, 'Missing UTC offset')
            dates.append(dt)
            raw = (archive / (acc+'.htm')).read_bytes()
            require(hashlib.sha256(raw).hexdigest()==s['sha256'], 'SEC file hash differs '+acc)
            doc = html.fromstring(raw, parser=html.HTMLParser(encoding='utf-8'))
            def node(path):
                arr=doc.xpath(path)
                require(len(arr)==1, 'Expected one source element: '+path)
                return arr[0]
            table=node(s['table_xpath'])
            fields={}; required=set(inp.keys())-{'accepted_at_utc','url','accession'}
            require(required==s['spans'].keys(), 'Unverified input fields')
            for field, where in s['spans'].items():
                elem=node(where['xpath']); text=visible(elem)
                start,end=where['start'],where['end']
                require(0<=start<end<=len(text) and text[start:end]==inp[field], 'Source span mismatch '+field)
                fields[field]=elem
            for field in ('text','column_context','unit_context','period_context'):
                require(table in fields[field].iterancestors(), 'Source outside selected table: '+field)
            coords=colrange(table); amt=fields['text']; col=fields['column_context']
            require(visible(amt) == inp['text'], 'Amount must occupy the selected cell')
            require(coords[amt] <= coords[col], 'Selected amount outside its stated column')
            rowfield=s['same_row_field']; require(amt.getparent() is fields[rowfield].getparent(), 'Wrong amount row or accounting measure')
            if s['period_column_group']:
                require(coords[amt] <= coords[fields['period_context']], 'Incorrect period group')
            print(pair['id'],side,acc,'source verified')
        require(dates[0]<dates[1], 'Reversed order')
    require(seen==documents.keys(), 'Proof and input cover different filings')
    print(f'{len(pairs)} pairs, {len(seen)} complete originals verified')

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',type=Path,required=True)
    p.add_argument('--input',type=Path,default=HERE/'source-pack.json')
    p.add_argument('--proof',type=Path,default=HERE/'source-proof.json')
    a=p.parse_args()
    verify(a.input,a.proof,a.archive)
