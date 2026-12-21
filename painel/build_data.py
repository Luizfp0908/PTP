"""Monta a base (objeto DATA) do painel a partir das exportações CSV do ServiceNow.

Uso: python3 build_data.py <csv_demandas> <csv_projetos> <csv_status> <html_anterior> <saida.json>

Os CSVs vêm em Windows-1252; tudo é gravado em UTF-8.
Campos que os CSVs não trazem (baseline, orçamento PEP/OE, CRs, DAS, retrocessos,
previsão da planilha) são herdados da versão anterior do painel, por número de projeto
ou de demanda, e marcados na base com a fonte.
"""
import csv
import datetime as dt
import json
import re
import sys
import unicodedata

dem_path, proj_path, status_path, old_html, out_path = sys.argv[1:6]

PORTS = {'Industrial Papéis', 'Florestal', 'Papelão Ondulado', 'Industrial Celulose', 'Embalagem Sacos'}
ANO_INI, ANO_FIM = 2026, 2028


def read_csv(path):
    raw = open(path, 'rb').read()
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError:
        text = raw.decode('cp1252')
    return list(csv.DictReader(text.splitlines()))


def money(s):
    s = (s or '').replace('R$', '').replace('.', '').replace(',', '.').replace(' ', '').strip()
    neg = s.startswith('-')
    s = s.lstrip('-')
    try:
        v = float(s or 0)
    except ValueError:
        v = 0.0
    return -v if neg else v


def num(s):
    try:
        return float((s or '').replace(',', '.'))
    except ValueError:
        return 0.0


def date(s):
    s = (s or '').strip()
    if len(s) < 10:
        return None
    return f'{s[6:10]}-{s[3:5]}-{s[0:2]}'


def days(a, b):
    return (dt.date.fromisoformat(a) - dt.date.fromisoformat(b)).days


def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return set(w for w in re.findall(r'[a-z0-9]+', s) if len(w) > 2)


# ---------- base anterior (campos que os CSVs não têm) ----------
html = open(old_html, encoding='utf-8').read()
m = re.search(r'^const DATA=(\{.*\});\s*$', html, re.M)
OLD = json.loads(m.group(1))
OPJ = {p['id']: p for p in OLD['PJ']}
ODM = {d['id']: d for d in OLD['DM']}

dem_rows = read_csv(dem_path)
proj_rows = read_csv(proj_path)
status_rows = read_csv(status_path)
DEM = {r['number']: r for r in dem_rows}

# data de referência: o registro mais recente nas exportações
stamps = [date(r['opened_at']) for r in dem_rows if r.get('opened_at')]
HOJE = max(s for s in stamps if s)

WS_CODE = {'PTP - Plan to Produce': 'PTP', 'ATR - Acquire to Retire': 'ATR', 'Projetos de Infraestrutura': 'INF',
           'OTC - Order to cash': 'OTC', 'STP - Source to Pay': 'STP', 'Digital LAB': 'DLAB'}


def ws_of(label):
    label = (label or '').strip()
    if not label:
        return 'SEM', 'Sem workstream'
    return WS_CODE.get(label, 'OUT'), label


FASE = {'Paralyzed': 'Paralisada', 'Canceled': 'Cancelado'}
BT = {'Expected in IT Budget': 'Previsto em orçamento de TI', 'Predicted in Business Budget': 'Previsto em orçamento do negócio',
      'No Cost': 'Sem custo', 'Candidate to use Bolsão': 'Candidata ao bolsão'}
TIPO = {'Operational Efficiency': 'Eficiência operacional', 'Enhacement': 'Melhoria', 'Strategic': 'Estratégico',
        'Laws and Regulations': 'Leis e regulamentações', 'Risk': 'Risco'}
CLS = {'Operational Continuity': 'Continuidade operacional', 'Study': 'Estudo', 'Special Projects': 'Projetos especiais', 'Smart': 'Smart'}
ETAPA = {'Entrance': 'Entrada', 'Architecture specification': 'Arquitetura', 'Classification': 'Classificação',
         'Paralyzed': 'Classificação (paralisada)', 'Financial Validation': 'Validação Financeira', 'IT Governance': 'Governança de TI'}
STATUS = {'Entrance': 'Entrada', 'Architecture specification': 'Detalhamento de arquitetura', 'Classification': 'Classificação',
          'Paralyzed': 'Paralisada', 'Financial Validation': 'Validação Financeira', 'IT Governance': 'Governança de TI'}
MOTIVO = {'Entrance': 'Triagem inicial (sem anotações)', 'Architecture specification': 'Escopo / arquitetura em definição',
          'Classification': 'Em classificação', 'Paralyzed': 'Paralisada', 'Financial Validation': 'Aguardando validação financeira',
          'IT Governance': 'Governança de TI'}
TRN = {'Fast track': 'Fast track', 'Padrão': 'Padrão', 'Estudo': 'Estudo', 'Simplificado': 'Simplificado'}


def porte(inv, meses, tr):
    ip = None if not inv else 1 if inv <= 300_000 else 2 if inv <= 1_800_000 else 3
    pp = None if not meses else 1 if meses <= 6 else 2 if meses <= 12 else 3
    cp = {'Fast track': 1, 'Simplificado': 2, 'Estudo': 2, 'Padrão': 3}.get(tr)
    known = [x for x in (ip, pp, cp) if x]
    if not known:
        return ip, pp, cp, None
    pts = (ip or 2) + (pp or 2) + (cp or 2)
    return ip, pp, cp, 'P' if pts <= 4 else 'M' if pts <= 6 else 'G'


def is_sap(title, old):
    if old and old.get('ssrc') == 'aplicação impactada':
        return old['sap'], old['ssrc'], old['app']
    return ('SAP' if re.search(r'\bSAP\b|\bS/?4\b|ECC', title or '') else 'Não SAP'), 'título (inferido)', '—'


# ---------- ligação projeto -> demanda ----------
def find_demand(p):
    if p['number'] in OPJ and OPJ[p['number']].get('dem') in DEM:
        return OPJ[p['number']]['dem']
    pep = p['u_pep'].strip()
    if pep:
        c = [d for d in dem_rows if d['stage'] == 'project' and d['u_pep'].strip() == pep]
        if len(c) == 1:
            return c[0]['number']
    nm = p['short_description'].strip().lower()
    c = [d for d in dem_rows if d['stage'] == 'project' and d['short_description'].strip().lower() == nm]
    if len(c) == 1:
        return c[0]['number']
    return None


# ---------- projetos ----------
PJ, FONTE = [], {'baseline_herdada': 0, 'baseline_ausente': 0, 'orc_herdado': 0, 'novos': []}
for r in proj_rows:
    fim = date(r['end_date'])
    if r['top_portfolio'] not in PORTS or not fim or not (ANO_INI <= int(fim[:4]) <= ANO_FIM):
        continue
    pid = r['number']
    o = OPJ.get(pid)
    dem_id = find_demand(r)
    d = DEM.get(dem_id, {})
    ws, wsl = ws_of(r['demand.ref_tsp2_demand.u_principal_workstream'] or d.get('u_principal_workstream'))
    fase = FASE.get(r['phase'], r['phase'])
    tr = TRN.get(d.get('u_tech_review')) or (o or {}).get('tr') or 'Sem dado'
    estudo = tr == 'Estudo' or d.get('u_classification') == 'Study'
    grupo = 'Cancelado' if r['state'] == 'Canceled' or fase == 'Cancelado' else 'Estudo' if estudo else 'Projeto'

    fimbase = o['fimbase'] if o and o.get('fimbase') else None
    if fimbase:
        FONTE['baseline_herdada'] += 1
    else:
        FONTE['baseline_ausente'] += 1
    desvio = days(fim, fimbase) if fimbase else 0
    closed = r['state'] == 'Closed'
    if grupo == 'Cancelado':
        sit = 'Cancelado'
    elif closed:
        sit = 'Concluído com atraso' if desvio > 0 else 'Concluído no prazo'
    else:
        sit = 'Ativo atrasado' if desvio > 0 or fim < HOJE else 'Ativo no prazo'

    capex, opex = money(r['capex_cost']), money(r['opex_cost'])
    custo = capex + opex
    orc = (o or {}).get('orc') or 0.0
    if orc:
        FONTE['orc_herdado'] += 1
    spic = {'Green': 'Verde', 'Yellow': 'Amarelo', 'Red': 'Vermelho'}.get(r['u_spi'], 'Sem dado')
    cpic = {'Green': 'Verde', 'Yellow': 'Amarelo', 'Red': 'Vermelho', 'Blue': 'Azul'}.get(r['u_cpi'], 'Sem dado')
    bt = BT.get(d.get('u_budget_type')) or (o or {}).get('bt') or 'Sem dado'
    if not o:
        FONTE['novos'].append(pid)
    PJ.append({
        'id': pid, 'n': r['short_description'].strip(), 'ws': ws, 'wsl': wsl,
        'gp': r['project_manager'] or '—', 'fase': fase, 'sit': sit, 'grupo': grupo,
        'desvio': desvio, 'cr': (o or {}).get('cr', 'Sem dado'), 'ncr': (o or {}).get('ncr', 0),
        'das': (o or {}).get('das', 'Sem dado'),
        'capex': capex, 'opex': opex, 'custo': custo, 'orc': orc, 'real': money(r['work_cost']),
        'cpi': num(r['u_cpi_value']), 'spi': 0, 'spic': spic, 'cpic': cpic, 'st': {'Green': 'Verde', 'Yellow': 'Amarelo', 'Red': 'Vermelho'}.get(r['status'], 'Sem status'),
        'pct': round(num(r['percent_complete'])), 'plan': round(num(r['u_percent_planned'])),
        'ano': int(fim[:4]), 'port': r['top_portfolio'], 'tr': tr, 'bt': bt,
        'fimbase': fimbase, 'fim': fim, 'ini': date(r['start_date']), 'dem': dem_id,
        'acima': bool(orc) and custo > orc + 1 and grupo != 'Cancelado',
        'state': r['state'], 'pep': r['u_pep'].strip(),
    })
PJIDS = {p['id'] for p in PJ}

# ---------- roadmap: itens de projeto + demandas em aberto ----------
DM = []
for p in PJ:
    d = DEM.get(p['dem'])
    o = ODM.get(p['dem']) or ODM.get(p['id']) or {}
    meses = round(days(p['fim'], p['ini']) / 30.44, 1) if p['ini'] else None
    ip, pp, cp, size = porte(p['custo'], meses, p['tr'])
    sap, ssrc, app = is_sap(p['n'], o)
    DM.append({
        'id': p['dem'] or p['id'], 't': (d or {}).get('short_description', p['n']).strip(), 'ws': p['ws'], 'port': p['port'],
        'ano': p['ano'],
        'delib': ('Sim' if d['u_prioritized'] == 'true' else 'Não') if d else 'Sem dado',
        'ddelib': date(d['u_date_it_was_prioritized']) if d and d['u_date_it_was_prioritized'] else None,
        'criada': date(d['opened_at']) if d else None, 'fimdem': date(d['u_data_termino_previsto']) if d else None,
        'proj': p['id'], 'pn': p['n'], 'ini': p['ini'], 'fim': p['fim'], 'fase': p['fase'], 'grupo': p['grupo'], 'sit': p['sit'],
        'status': 'Concluído (virou projeto)' if d else 'Projeto sem demanda', 'prev': None, 'etapa': None, 'motivo': None,
        'bt': p['bt'], 'orc': p['bt'].startswith('Previsto'), 'inv': p['custo'], 'invsrc': 'projeto (CAPEX + OPEX)',
        'meses': meses, 'psrc': 'projeto', 'tr': p['tr'], 'ip': ip, 'pp': pp, 'cp': cp, 'size': size,
        'sap': sap, 'ssrc': ssrc, 'app': app,
        'tipo': TIPO.get((d or {}).get('u_type'), '—'), 'cls': CLS.get((d or {}).get('u_classification'), '—'),
    })

linked = {p['dem'] for p in PJ if p['dem']}
abertas = []
for d in dem_rows:
    if d['u_dti_portfolio'] not in PORTS or d['stage'] != 'demand' or d['state'] in ('Canceled', 'Concluded') or d['number'] in linked:
        continue
    o = ODM.get(d['number']) or {}
    ws, _ = ws_of(d['u_principal_workstream'])
    ini, fim = date(d['u_data_inicio_prevista']), date(d['u_data_termino_previsto'])
    inv = money(d['total_costs'])
    meses = round(days(fim, ini) / 30.44, 1) if ini and fim and fim > ini else None
    tr = TRN.get(d['u_tech_review'])
    ip, pp, cp, size = porte(inv, meses, tr)
    etapa = ETAPA.get(d['state'], d['state'])
    sap, ssrc, app = is_sap(d['short_description'], o)
    prev = o.get('prev') if o.get('etapa') and o.get('etapa', '').split(' (')[0] == etapa.split(' (')[0] else None
    bt = BT.get(d['u_budget_type'], 'Sem dado')
    item = {
        'id': d['number'], 't': d['short_description'].strip(), 'ws': ws, 'port': d['u_dti_portfolio'],
        'ano': int((prev or fim or HOJE)[:4]),
        'delib': 'Sim' if d['u_prioritized'] == 'true' else 'Não',
        'ddelib': date(d['u_date_it_was_prioritized']) if d['u_date_it_was_prioritized'] else None,
        'criada': date(d['opened_at']), 'fimdem': fim, 'dini': ini, 'proj': None, 'pn': None, 'ini': None, 'fim': None,
        'fase': None, 'grupo': None, 'sit': None, 'status': STATUS.get(d['state'], d['state']), 'prev': prev,
        'etapa': etapa, 'motivo': o.get('motivo') if o.get('etapa') == etapa and o.get('motivo') else MOTIVO.get(d['state'], 'Sem motivo registrado'),
        'bt': bt, 'orc': bt.startswith('Previsto'), 'inv': inv, 'invsrc': 'demanda (custo total planejado)',
        'meses': meses, 'psrc': 'demanda (datas previstas)', 'tr': tr, 'ip': ip, 'pp': pp, 'cp': cp, 'size': size,
        'sap': sap, 'ssrc': ssrc, 'app': app, 'tipo': TIPO.get(d['u_type'], '—'), 'cls': CLS.get(d['u_classification'], '—'),
    }
    abertas.append(item)
DM += abertas

# itens da planilha que ainda não estão no SPM: ficam se nenhuma demanda nova cobre o mesmo título
novos_planilha, absorvidos = [], []
for o in OLD['DM']:
    if not o['id'].startswith('NOVO'):
        continue
    tk = norm(o['t'])
    hit = [a for a in abertas if a['id'] not in ODM and len(tk & norm(a['t'])) >= max(2, int(len(tk) * .6))]
    if hit:
        absorvidos.append((o['id'], hit[0]['id']))
    else:
        novos_planilha.append(o)
DM += novos_planilha

# ---------- CRs e retrocessos (PDFs anteriores), restritos ao recorte ----------
WSOF = {p['id']: p['ws'] for p in PJ}
CRX = [dict(c, ws=WSOF[c['p']]) for c in OLD['CRX'] if c['p'] in PJIDS]
CRS = [dict(c, ws=WSOF[c['p']]) for c in OLD['CRS'] if c['p'] in PJIDS]
RET = OLD['RET']

META = {
    'hoje': HOJE,
    'csv': {'demandas': len(dem_rows), 'projetos': len(proj_rows), 'status': len(status_rows)},
    'baseline_herdada': FONTE['baseline_herdada'], 'baseline_ausente': FONTE['baseline_ausente'],
    'orc_herdado': FONTE['orc_herdado'], 'novos': FONTE['novos'],
    'abertas': len(abertas), 'abertas_antes': sum(1 for o in OLD['DM'] if not o['proj'] and not o['id'].startswith('NOVO')),
    'planilha': len(novos_planilha), 'absorvidos': absorvidos,
    'sem_demanda': sum(1 for p in PJ if not p['dem']),
}
out = {'PJ': PJ, 'DM': DM, 'CRS': CRS, 'RET': RET, 'TAB': OLD['TAB'], 'CRX': CRX, 'META': META}
json.dump(out, open(out_path, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print(json.dumps(META, ensure_ascii=False, indent=1))
print('PJ', len(PJ), 'DM', len(DM), 'CRX', len(CRX))
