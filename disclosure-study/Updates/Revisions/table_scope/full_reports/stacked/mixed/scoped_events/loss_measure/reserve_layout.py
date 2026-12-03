"""Read a CSS-positioned incurred-loss schedule and independently reconcile its net iXBRL note."""
from collections import defaultdict
from datetime import date
from decimal import Decimal
import re

from lxml import html

import reserve

visible = reserve.locator.visible
proof = reserve.locator.proof
SCHEDULE = "us-gaap:ScheduleOfLiabilityForUnpaidClaimsAndClaimsAdjustmentExpense"
REINSURANCE = "us-gaap:ScheduleOfCededCreditRiskByReinsurerTextBlock"
NUMBER = reserve.DIGITS
PERIOD = re.compile(r"(?:three months|six months|nine months|years?|twelve months) ended [A-Za-z]+ \d{1,2},?",re.I)


def position(node):
    if node is None or node.tag != "div":
        return None
    style = node.get("style","")
    left = re.search(r"\bleft\s*:\s*([\d.]+)px\b",style,re.I)
    top = re.search(r"\btop\s*:\s*([\d.]+)px\b",style,re.I)
    if left and top and re.search(r"\bposition\s*:\s*absolute\b",style,re.I):
        return float(left[1]),float(top[1])
    return None


def line_records(doc, event):
    """Track consolidated and segment boundaries and event-specific recovery exclusions in source order."""
    pages = defaultdict(dict)
    scope = None
    exclusions = {}
    for node in doc.xpath("//div[contains(@style,'absolute')]"):
        if not node.text or len(node) >= 70 or not position(node) or reserve.narrative.hidden(node):
            continue
        text = visible(node)
        if len(text) > 400:
            continue
        if re.search(r"summary of (?:the |our )?consolidated (?:net income|results)",text,re.I):
            scope = node
        if not text.lower().startswith("total") and re.fullmatch(
                r"(?:[a-z -]+ (?:segment|division)(?: results)?|segment results)\.?",text,re.I):
            scope = None
        if event.lower() in text.lower():
            qualifier = re.search(r"recovery under (?:the )?([\w -]{2,45}?) is (not )?included in the company.s estimate for "
                                  + re.escape(event) + r"\b",text,re.I)
            if qualifier:
                exclusions.setdefault(qualifier[1].casefold(),{})[bool(qualifier[2])] = node
        if scope is not None and event.split()[-1].lower() in text.lower():
            pages[node.getparent()][node] = scope
    return pages,exclusions


def units_and_period(doc, source):
    context, usd = reserve.contexts(doc,source)
    if not context:
        return None
    groups = defaultdict(dict)
    for fact in doc.xpath("//*[name()='ix:nonfraction']"):
        name = fact.get("name")
        if (name not in reserve.TAGS or fact.get("contextref") not in context or fact.get("unitref") not in usd
                or reserve.narrative.hidden(fact)):
            continue
        block = next((p for p in fact.iterancestors() if p.tag == "ix:nonnumeric"),None)
        if block is not None and block.get("name") not in (SCHEDULE,REINSURANCE):
            continue
        if block is None and name != reserve.NET:
            continue
        cell = next((p for p in fact.iterancestors() if position(p)),None)
        if cell is None:
            continue
        x,y = position(cell)
        siblings = [n for n in cell.getparent() if position(n) and not reserve.narrative.hidden(n)]
        row_labels = [n for n in siblings if position(n)[1] == y and position(n)[0] < x and len(visible(n)) > 2
                      and re.search(r"[a-z]",visible(n),re.I)]
        if len(row_labels) != 1:
            continue
        label = visible(row_labels[0])
        titles = [n for n in siblings if re.fullmatch(r"(?:Condensed )?Consolidated statements? of (?:operations|income)",
                                                       visible(n),re.I)]
        if block is None and (not titles or not reserve.LOSS_LABEL.fullmatch(label)):
            continue
        group = groups[block if block is not None else cell.getparent()]
        if name in group:
            return None
        value = reserve.numeric_fact(fact)
        decimals = fact.get("decimals","")
        if value is None or not re.fullmatch(r"-?\d{1,2}",decimals):
            return None
        increment = Decimal(10) ** -int(decimals)
        printed = visible(fact)
        display = Decimal(10) ** (Decimal(printed.replace(",","")).as_tuple().exponent + int(fact.get("scale","0")))
        if increment != display:
            return None
        group[name] = (value,increment,fact,cell,row_labels[0],titles)
    statements, notes = [], []
    for block, g in groups.items():
        name = block.get("name")
        if name is None and reserve.NET in g:
            statements.append(g[reserve.NET])
            continue
        if name == SCHEDULE:
            keys = (reserve.CURRENT,reserve.PRIOR,reserve.RESERVE)
            labels = ("current year", "prior years?", "total incurred losses and (?:LAE|loss adjustment expenses)")
            signs = (1,1)
        elif name == REINSURANCE:
            keys = (reserve.DIRECT,reserve.ASSUMED,reserve.CEDED,reserve.NET)
            labels = ("direct","assumed","ceded","net incurred losses and (?:LAE|loss adjustment expenses)")
            signs = (1,1,-1)
        else:
            continue
        if not all(key in g for key in keys):
            continue
        facts = [g[k] for k in keys]
        if not all(re.fullmatch(label,visible(f[4]),re.I) for f,label in zip(facts,labels)):
            return None
        total = facts[-1]
        if name == SCHEDULE and not all(re.search(s,visible(block),re.I) for s in (
                "net reserves beginning of period","less reinsurance recoverables","net reserves end of period")):
            return None
        components = sum(sign*f[0] for sign,f in zip(signs,facts[:-1]))
        for sign,(value,_,fact,cell,_,_) in zip(signs,facts[:-1]):
            printed = visible(cell).replace(",","").strip()
            if not re.fullmatch(r"\(?-?\d+(?:\.\d+)?\)?",printed):
                return None
            signed = -Decimal(printed[1:-1]) if printed.startswith("(") and printed.endswith(")") else Decimal(printed)
            if signed * Decimal(10)**int(fact.get("scale","0")) != sign*value:
                return None
        # Rounding an independently printed component and rounding the final sum
        # can move them apart. Intersect their intervals at their own printed precision.
        radius = sum(f[1] for f in facts)/2
        if abs(components-total[0]) >= radius:
            return None
        notes.append((name,total,facts,components,radius))
    if len(statements) != 1 or not notes:
        return None
    statement, = statements
    if any(n[1][0] != statement[0] for n in notes):
        return None
    name,total,facts,components,radius = max(notes,key=lambda r:r[0]==REINSURANCE)
    ev = {"basis":proof(total[4]),"net_note_total":proof(total[2]),"consolidated_incurred":proof(statement[2]),
          "statement_heading":proof(statement[5][0]),"scope":proof(context[statement[2].get("contextref")]),
          "reporting_currency":proof(usd[statement[2].get("unitref")])}
    annotation = []
    for value,increment,fact,cell,label,_ in facts:
        key = re.sub(r"\W+","_",visible(label).lower()).strip("_")
        ev["note_"+key] = proof(cell)
        annotation.append({"label":visible(label),"printed":visible(cell),"xbrl_signed_usd":int(value),
                           "display_increment_usd":int(increment),"decimals":int(fact.get("decimals")),
                           "scale":int(fact.get("scale","0"))})
    return statement[0],ev,{"components_and_total":annotation,"signed_component_sum_usd":int(components),
                            "note_total_usd":int(total[0]),"rounding_radius_usd":str(radius)}


def rows_for_page(page):
    return [(n,*position(n),visible(n)) for n in page if position(n) and
            not n.xpath(".//div[contains(@style,'position:absolute')]") and not reserve.hidden_content(n)]


def schedule(rows, end, total, before_y):
    """Use row baselines and column spacings from the headers, preserving separate ratio columns."""
    matches = []
    for n,x,y,txt in rows:
        if y >= before_y or not PERIOD.fullmatch(txt):
            continue
        date_text = re.sub(r"^years\b","year",txt,flags=re.I).rstrip(",") + ", " + str(end.year)
        if not reserve.dated(date_text,end):
            continue
        later = [r for r in rows if y < r[2] < before_y]
        year = next((r for r in later if re.fullmatch(r"(19|20)\d\d",r[3])),None)
        if not year or year[3] != str(end.year):
            continue
        headers = [r for r in later if r[2] < year[2]]
        group = {r[3].lower():r for r in headers}
        wanted = ("current","year","total","incurred")
        if any(sum(r[3].lower()==k for r in headers)!=1 for k in wanted):
            continue
        units = [r for r in headers if re.fullmatch(r"\(?\s*(?:USD|dollars?) in (?:millions|thousands|billions)\s*\)?",r[3],re.I)]
        if len(units)!=1:
            continue
        scale = reserve.locator.FACTORS[re.search(r"millions|thousands|billions",units[0][3],re.I)[0].lower()]
        next_year = min((r[2] for r in later if r[2] > year[2] and r[1] == year[1] and re.fullmatch(r"(19|20)\d\d",r[3])),
                        default=before_y)
        section = [r for r in later if year[2] < r[2] < next_year]
        values = {}
        for role,pattern,header,sub in (("current_catastrophes",r"catastrophes?(?: losses)?","current","year"),
                                        ("operating_total",r"total(?: segment)?","total","incurred")):
            label = [r for r in section if r[1]==year[1] and re.fullmatch(pattern,r[3],re.I)]
            if len(label)!=1:
                break
            def column(cell, row):
                ordered = sorted((r for r in headers if r[2] == row[2]),key=lambda r:r[1])
                distances = [abs(cell[1]-r[1]) for r in ordered]
                return (distances.count(min(distances))==1 and ordered[distances.index(min(distances))] == row)
            candidates = [r for r in section if r[2] == label[0][2] and NUMBER.fullmatch(r[3])
                          and column(r,group[header]) and column(r,group[sub])]
            if len(candidates)!=1:
                break
            cell, = candidates
            values[role] = cell
        if "operating_total" not in values:
            continue
        if Decimal(values["operating_total"][3].replace(",",""))*scale != total:
            continue
        ev = {"table_period":proof(n),"table_year":proof(year[0]),"table_unit":proof(units[0][0]),
              **{key:proof(group[key][0]) for key in wanted},**{key:proof(r[0]) for key,r in values.items()}}
        matches.append((Decimal(values["current_catastrophes"][3].replace(",",""))*scale,ev))
    return matches


def locate(raw,event,source):
    if not re.fullmatch(r"(?:hurricane|tropical storm|cyclone|typhoon)\s+[a-z-]+",event,re.I):
        return []
    doc = html.fromstring(raw,parser=html.HTMLParser(encoding="utf-8"))
    net = units_and_period(doc,source)
    if net is None:
        return []
    total, note, rounding = net
    end = date.fromisoformat(source["report_date"])
    storm = re.compile(r"(?<![\w-])(?P<event>"+re.escape(event)+r")\s*\(\s*"+reserve.narrative.MONEY+r"\s*\)",re.I)
    amount_heading = re.compile(r"\bincurred losses and (?:LAE|loss adjustment expenses)\s+(?:increased|decreased|rose|fell)"
                                r".{0,45}?\bto\s+"+reserve.narrative.MONEY,re.I)
    records = []
    pages, recoveries = line_records(doc,event)
    if any(len(statuses)!=1 for statuses in recoveries.values()):
        return []
    measure = reserve.narrative.METRIC
    for instrument,statuses in sorted(recoveries.items()):
        excluded,node = next(iter(statuses.items()))
        measure += "; " + ("excludes" if excluded else "includes") + " recovery under " + instrument
        note["recovery_"+instrument.replace(" ","_")] = proof(node)
    for page,scopes in pages.items():
        rows = rows_for_page(page)
        if not any(re.search(r"\b(?:table|schedule)s? presents? our incurred losses",r[3],re.I) for r in rows):
            continue
        for i,(node,x,y,txt) in enumerate(rows):
            match = storm.search(txt)
            if not match or node not in scopes or len(list(storm.finditer(txt))) != 1:
                continue
            # Reconstruct a few immediately preceding lines from the same x baseline;
            # separate columns or headings must not complete an isolated storm phrase.
            fragment = [rows[i]]
            for prev in reversed(rows[max(0,i-12):i]):
                if abs(prev[1]-x)>1 or not (0 < fragment[0][2]-prev[2] <= 25):
                    break
                fragment.insert(0,prev)
                if amount_heading.search(prev[3]):
                    break
            joined = " ".join(r[3] for r in fragment)
            target_pos = len(joined)-len(txt)+match.start()
            openings = list(reserve.CATASTROPHE.finditer(joined[:target_pos]))
            headings = list(amount_heading.finditer(joined[:target_pos]))
            if not openings or not headings:
                continue
            cat, grand = openings[-1], headings[-1]
            intro = joined[cat.end():target_pos]
            if (grand.end()>=cat.start() or not reserve.dated(intro,end) or not re.search(r"\brelated\b",intro,re.I)
                    or re.search(r"[;.!?]|\b(?:and|or|together with)\s+(?:the\s+)?$",intro,re.I)
                    or reserve.UNSAFE.search(joined[cat.start():target_pos])
                    or reserve.narrative.FOREIGN.search(joined[grand.start():target_pos])
                    or not reserve.matches_rounding(reserve.money(grand),total)):
                continue
            options = [(v,ev) for v,ev in schedule(rows,end,total,fragment[0][2]) if reserve.matches_rounding(reserve.money(cat),v)]
            if len(options)!=1:
                continue
            subtotal, geometry = options[0]
            usd,_ = reserve.money(match)
            if usd > subtotal or usd != usd.to_integral_value():
                continue
            ev = {**note,**geometry,"operating_scope":proof(scopes[node]),
                  "amount":reserve.narrative.span(node,txt,match.start("money"),len(match["money"])),
                  "event":reserve.narrative.span(node,txt,match.start("event"),len(match["event"])),
                  "narrative_total":proof(fragment[0][0]),"narrative_period_and_amount":proof(node)}
            records.append({"event":event,"footprint":"event","entity_scope":"consolidated","basis":"net",
                            "measure":measure,"period_start":end.replace(month=1,day=1).isoformat(),
                            "period_end":source["report_date"],"usd":int(usd),"source_kind":"positioned_reconciled_incurred",
                            "evidence":ev,"rounding":rounding})
    return records
