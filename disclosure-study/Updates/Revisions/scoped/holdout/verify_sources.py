"""Verify the scoped SEC excerpt evidence against archived primary HTML."""

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
import re
from urllib.parse import urlsplit


HERE = Path(__file__).resolve().parent


def require(condition, explanation):
    if not condition:
        raise ValueError(explanation)


def text(node):
    return ' '.join(node.text_content().split())


def one(root, path):
    # HTML-mode lxml preserves ix: names literally rather than as XML namespaces.
    xpath = re.sub(r'/([\w-]+:[\w-]+)', r"/*[name()='\1']", path)
    results = root.xpath(xpath)
    require(len(results) == 1, f'Expected one source element at {path}, got {len(results)}')
    return results[0]


def location(root, pointer, expected):
    node = one(root, pointer['xpath'])
    content = text(node)
    start, end = pointer['start'], pointer['end']
    require(0 <= start < end <= len(content), f'Invalid offsets at {pointer["xpath"]}')
    require(content[start:end] == expected, f'Quoted text differs at {pointer["xpath"]}')
    return node


def positions(table):
    """Map a cell to its logical columns, respecting grouping spans."""
    result = {}
    occupied_until = {}
    for row_index, row in enumerate(table.xpath('./tr|./thead/tr|./tbody/tr')):
        column = 0
        for cell in row.xpath('./th|./td'):
            width = int(cell.get('colspan', '1'))
            height = int(cell.get('rowspan', '1'))
            while any(occupied_until.get(column + step, 0) > row_index for step in range(width)):
                column += 1
            for coordinate in range(column, column + width):
                occupied_until[coordinate] = row_index + height
            result[cell] = range(column, column + width)
            column += width
    return result


def verify_table(document, proof, side):
    table = one(document, proof['table_xpath'])
    anchors = {name: one(document, path) for name, path in proof['anchors'].items()}
    cell, header = anchors['amount_cell'], anchors['header_row']
    for node in anchors.values():
        require(table in node.iterancestors(), 'An amount, row or header lies outside the scoped table')
    require(text(cell) == side['text'], 'Printed table amount changed')

    columns = positions(table)
    col = set(columns[cell])
    matching = [item for item in header.xpath('./th|./td')
                if text(item) == side['column_context'] and col <= set(columns[item])]
    require(len(matching) == 1, 'Selected cell does not align with its declared column')

    if 'event_row' in anchors:
        row = anchors['event_row']
        require(cell.getparent() is row, 'Selected amount is outside its storm row')
        require(any(text(item) == side['event_anchor'] for item in row.xpath('./th|./td')),
                'Storm label is absent from the amount row')
    else:
        row = anchors['scope_row']
        require(cell.getparent() is row, 'Selected amount is outside its accounting row')
        require(text(matching[0]) == side['event_anchor'], 'Storm label differs in the column header')
        require(any(text(item) == side['scope_context'] for item in row.xpath('./th|./td')),
                'Accounting row label differs')

    context = proof['context_spans']
    unit = location(document, context['unit_context'], side['unit_context'])
    require(table in unit.iterancestors(), 'Scale locator belongs to a different table')
    table_definition = side.get('entity_scope_context', side['scope_context'])
    definition = location(document, context['local_table_definition'], table_definition)
    require(definition.getparent() in {table.getparent(), table.getparent().getprevious()}
            or definition is table.getparent().getprevious(), 'Scope definition is outside the adjacent table heading')
    if 'scope_title' in context:
        title = location(document, context['scope_title'], side['scope_context'])
        require(title.getparent() is table.getparent() or title is table.getparent().getprevious(),
                'Scope title is outside the selected table heading')

    if 'period_context' in side:
        period = side['period_context']
        if 'event_row' in anchors:
            period_rows = [item for item in columns if text(item) == period]
            require(len(period_rows) == 1, 'Selected period heading is missing or ambiguous')
            period_heading = period_rows[0]
            next_headings = [columns[item].start for item in period_heading.itersiblings() if text(item)]
            require(next_headings and columns[period_heading].start <= min(col) < min(next_headings),
                    'Selected Total is not in the requested period group')
        else:
            require(any(text(item) == period for item in header.xpath('./th|./td')),
                    'Selected storm column does not share the declared period header')
    if 'currency_context' in side:
        require(text(cell.getprevious()) == side['currency_context'], 'Currency cell does not match')


def verify_prose(document, proof, side):
    spans = proof['spans']
    source = location(document, spans['text'], side['text'])
    for field in ('event_anchor', 'scope_context', 'unit_context', 'entity_scope_context'):
        expected = side.get(field)
        if field == 'entity_scope_context' and not expected and field in spans:
            expected = 'Our consolidated Losses and Loss Adjustment Expenses'
        if not expected:
            continue
        node = location(document, spans[field], expected)
        context = {source, *source.iterancestors()}.intersection({node, *node.iterancestors()})
        require(any(len(text(parent)) < 2500 for parent in context), f'{field} is outside the local prose section')


def archived_file(archive, key, src):
    filenames = [f'{key}.htm', f'{src["accession"]}.htm', Path(urlsplit(src['url']).path).name]
    for filename in filenames:
        path = archive / filename
        if path.is_file():
            return path
    raise ValueError(f'No archived HTML for {src["accession"]}; expected {", ".join(filenames)}')


def utc(value):
    stamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
    require(stamp.tzinfo is not None and stamp.utcoffset().total_seconds() == 0, 'Expected a UTC acceptance timestamp')
    return stamp


def verify(archive, input_path, proof_path):
    try:
        from lxml import html
    except ImportError as error:
        raise ValueError('This optional verification requires lxml. Install it with python -m pip install lxml.') from error

    packaged_proof = json.loads(proof_path.read_bytes())
    per_accession = {item['document']['accession']: (key, item) for key, item in packaged_proof.items()}
    require(len(per_accession) == len(packaged_proof), 'Duplicate proof accession')
    data = input_path.read_bytes()
    pairs = json.loads(data)
    accessions = set()
    for pair in pairs:
        require(utc(pair['before']['accepted_at_utc']) < utc(pair['after']['accepted_at_utc']),
                f'Incorrect SEC acceptance ordering for {pair["id"]}')
        for label in ('before', 'after'):
            source = pair[label]
            accession = source['accession']
            require(accession not in accessions, f'Duplicate filing accession {accession}')
            accessions.add(accession)
            key, proof = per_accession[accession]
            filing = proof['document']
            require(filing['url'] == source['url'] and utc(filing['acceptanceDateTime']) == utc(source['accepted_at_utc']),
                    f'Input source metadata do not match proof for {accession}')
            raw = archived_file(archive, key, filing).read_bytes()
            require(hashlib.sha256(raw).hexdigest() == filing['raw_html_sha256'], f'Original HTML SHA-256 differs for {accession}')
            document = html.fromstring(raw, parser=html.HTMLParser(encoding='utf-8'))
            try:
                check = verify_table if proof['kind'] == 'selected table cell' else verify_prose
                check(document, proof, source)
            except ValueError as error:
                raise ValueError(f'{pair["id"]} {label} {accession}: {error}') from error
            print(f'{pair["id"]} {label} {accession}: normalized source evidence verified')
    require(accessions == set(per_accession), 'Proof and input cover different filings')
    print(f'Verified {len(pairs)} comparison pairs, {len(accessions)} filings. Input SHA-256: {hashlib.sha256(data).hexdigest()}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True, help='Directory of downloaded SEC HTML; never modified')
    parser.add_argument('--input', type=Path, default=HERE / 'source-pack.json')
    parser.add_argument('--proof', type=Path, default=HERE / 'source-proof.json')
    args = parser.parse_args()
    try:
        verify(args.archive, args.input, args.proof)
    except (ValueError, KeyError, OSError) as error:
        parser.exit(1, f'Verification failed: {error}\n')


if __name__ == '__main__':
    main()
