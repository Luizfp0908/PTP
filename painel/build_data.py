"""Monta a base (objeto DATA) do painel usando somente as exportações CSV do ServiceNow.

Uso:
  python3 build_data.py <csv_demandas> <csv_projetos> <csv_status> <saida.json> [csv_tarefas]

- Os CSVs podem vir em UTF-8 ou Windows-1252; a saída é sempre UTF-8.
- csv_tarefas (opcional) alimenta a visão detalhada da linha do tempo. Colunas esperadas,
  na primeira linha: demanda, etapa, prazo (dd/mm/aaaa), status
  (status: Encerrado | Em atendimento | Pendente | Novo).
- Nenhum dado vem de fora dos CSVs: sem baseline, sem orçamento PEP/OE, sem CRs.
  Os indicadores do painel usam o que os CSVs trazem (ver META e a aba Método).
"""
import csv
import datetime as dt
import json
import re
import sys

dem_path, proj_path, status_path, out_path = sys.argv[1:5]
tasks_path = sys.argv[5] if len(sys.argv) > 5 else None

PORTS = {'Industrial Papéis', 'Florestal', 'Papelão Ondulado', 'Industrial Celulose', 'Embalagem Sacos'}
ANO_INI, ANO_FIM = 2026, 2028


def read_csv(path):
    raw = open(path, 'rb').read()
    try:
        text = raw.decode('utf-8-sig')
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
    if len(s) < 10 or s[2] != '/':
        return None
    return f'{s[6:10]}-{s[3:5]}-{s[0:2]}'


def days(a, b):
    return (dt.date.fromisoformat(a) - dt.date.fromisoformat(b)).days


dem_rows = read_csv(dem_path)
proj_rows = read_csv(proj_path)
status_rows = read_csv(status_path)
DEM = {r['number']: r for r in dem_rows}

# "hoje" é a data em que o painel é gerado (PAINEL_HOJE=aaaa-mm-dd fixa outra);
# DADOS_ATE é o registro mais recente nas exportações
import os
DADOS_ATE = max(d for d in (date(r['opened_at']) for r in dem_rows) if d)
HOJE = os.environ.get('PAINEL_HOJE') or dt.date.today().isoformat()

WS_CODE = {'PTP - Plan to Produce': 'PTP', 'ATR - Acquire to Retire': 'ATR', 'Projetos de Infraestrutura': 'INF',
           'OTC - Order to cash': 'OTC', 'STP - Source to Pay': 'STP', 'Digital LAB': 'DLAB'}


def ws_of(label):
    label = (label or '').strip()
    if not label:
        return 'SEM', 'Sem workstream'
    return WS_CODE.get(label, 'OUT'), label


COR = {'Green': 'Verde', 'Yellow': 'Amarelo', 'Red': 'Vermelho', 'Blue': 'Azul'}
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
MOTIVO = {'Entrance': 'Triagem inicial', 'Architecture specification': 'Escopo / arquitetura em definição',
          'Classification': 'Em classificação', 'Paralyzed': 'Paralisada', 'Financial Validation': 'Aguardando validação financeira',
          'IT Governance': 'Governança de TI'}
TRN = {'Fast track': 'Fast track', 'Padrão': 'Padrão', 'Estudo': 'Estudo', 'Simplificado': 'Simplificado'}


def porte(inv, meses, tr):
    ip = None if not inv else 1 if inv <= 300_000 else 2 if inv <= 1_800_000 else 3
    pp = None if not meses else 1 if meses <= 6 else 2 if meses <= 12 else 3
    cp = {'Fast track': 1, 'Simplificado': 2, 'Estudo': 2, 'Padrão': 3}.get(tr)
    if not any((ip, pp, cp)):
        return ip, pp, cp, None
    pts = (ip or 2) + (pp or 2) + (cp or 2)
    return ip, pp, cp, 'P' if pts <= 4 else 'M' if pts <= 6 else 'G'


def is_sap(title):
    return 'SAP' if re.search(r'\bSAP\b|\bS/?4\b|ECC', title or '') else 'Não SAP'


# ---------- ligação projeto -> demanda: PEP, depois título (os CSVs não trazem o vínculo) ----------
by_pep, by_title = {}, {}
for d in dem_rows:
    if d['stage'] != 'project':
        continue
    if d['u_pep'].strip():
        by_pep.setdefault(d['u_pep'].strip(), []).append(d['number'])
    by_title.setdefault(d['short_description'].strip().lower(), []).append(d['number'])


def find_demand(p):
    c = by_pep.get(p['u_pep'].strip()) if p['u_pep'].strip() else None
    if c and len(c) == 1:
        return c[0], 'PEP'
    c = by_title.get(p['short_description'].strip().lower())
    if c and len(c) == 1:
        return c[0], 'título'
    return None, None


# ---------- projetos ----------
PJ, link = [], {'PEP': 0, 'título': 0, None: 0}
for r in proj_rows:
    fim = date(r['end_date'])
    if r['top_portfolio'] not in PORTS or not fim or not (ANO_INI <= int(fim[:4]) <= ANO_FIM):
        continue
    dem_id, how = find_demand(r)
    link[how] += 1
    d = DEM.get(dem_id, {})
    ws, wsl = ws_of(r['demand.ref_tsp2_demand.u_principal_workstream'] or d.get('u_principal_workstream'))
    fase = FASE.get(r['phase'], r['phase'])
    tr = TRN.get(d.get('u_tech_review')) or 'Sem dado'
    estudo = tr == 'Estudo' or d.get('u_classification') == 'Study'
    grupo = 'Cancelado' if r['state'] == 'Canceled' or fase == 'Cancelado' else 'Estudo' if estudo else 'Projeto'
    spic = COR.get(r['u_spi'], 'Sem dado')
    closed = r['state'] == 'Closed'
    # prazo, só com o CSV: fim planejado vencido (ativos) ou SPI vermelho
    desvio = days(HOJE, fim) if not closed and grupo != 'Cancelado' and fim < HOJE else 0
    if grupo == 'Cancelado':
        sit = 'Cancelado'
    elif closed:
        sit = 'Concluído com atraso' if spic == 'Vermelho' else 'Concluído no prazo'
    else:
        sit = 'Ativo atrasado' if fim < HOJE or spic == 'Vermelho' else 'Ativo no prazo'
    capex, opex = money(r['capex_cost']), money(r['opex_cost'])
    custo = capex + opex
    real = money(r['work_cost'])
    pct, plan = round(num(r['percent_complete'])), round(num(r['u_percent_planned']))
    PJ.append({
        'id': r['number'], 'n': r['short_description'].strip(), 'ws': ws, 'wsl': wsl,
        'gp': r['project_manager'] or '—', 'fase': fase, 'sit': sit, 'grupo': grupo, 'desvio': desvio,
        'capex': capex, 'opex': opex, 'custo': custo, 'real': real,
        # base de comparação de custo = custo planejado, quando já há realizado lançado
        'orc': custo if real > 0 and custo > 0 else 0.0,
        'acima': real > 0 and custo > 0 and real > custo + 1 and grupo != 'Cancelado',
        'cpi': num(r['u_cpi_value']), 'spi': 0, 'spic': spic, 'cpic': COR.get(r['u_cpi'], 'Sem dado'),
        'st': COR.get(r['status'], 'Sem status'), 'pct': pct, 'plan': plan,
        'ano': int(fim[:4]), 'port': r['top_portfolio'], 'tr': tr,
        'bt': BT.get(d.get('u_budget_type'), 'Sem dado'),
        'fim': fim, 'ini': date(r['start_date']), 'dem': dem_id, 'link': how, 'state': r['state'], 'pep': r['u_pep'].strip(),
    })

# ---------- roadmap: um item por projeto + demandas em aberto ----------
DM = []
for p in PJ:
    d = DEM.get(p['dem'])
    meses = round(days(p['fim'], p['ini']) / 30.44, 1) if p['ini'] else None
    ip, pp, cp, size = porte(p['custo'], meses, p['tr'])
    DM.append({
        'id': p['dem'] or p['id'], 't': (d or {}).get('short_description', p['n']).strip(), 'ws': p['ws'], 'port': p['port'],
        'ano': p['ano'],
        'delib': ('Sim' if d['u_prioritized'] == 'true' else 'Não') if d else 'Sem dado',
        'ddelib': date(d['u_date_it_was_prioritized']) if d else None,
        'criada': date(d['opened_at']) if d else None, 'fimdem': date(d['u_data_termino_previsto']) if d else None,
        'dini': date(d['u_data_inicio_prevista']) if d else None,
        'proj': p['id'], 'pn': p['n'], 'ini': p['ini'], 'fim': p['fim'], 'fase': p['fase'], 'grupo': p['grupo'], 'sit': p['sit'],
        'status': 'Concluído (virou projeto)' if d else 'Projeto sem demanda ligada', 'prev': None, 'etapa': None, 'motivo': None,
        'bt': p['bt'], 'orc': p['bt'].startswith('Previsto'), 'inv': p['custo'], 'invsrc': 'projeto (CAPEX + OPEX)',
        'meses': meses, 'psrc': 'projeto', 'tr': p['tr'], 'ip': ip, 'pp': pp, 'cp': cp, 'size': size,
        'sap': is_sap(p['n']), 'ssrc': 'título (inferido)', 'app': '—',
        'tipo': TIPO.get((d or {}).get('u_type'), '—'), 'cls': CLS.get((d or {}).get('u_classification'), '—'),
    })

linked = {p['dem'] for p in PJ if p['dem']}
abertas = 0
for d in dem_rows:
    if d['u_dti_portfolio'] not in PORTS or d['stage'] != 'demand' or d['state'] in ('Canceled', 'Concluded') or d['number'] in linked:
        continue
    abertas += 1
    ws, _ = ws_of(d['u_principal_workstream'])
    ini, fim = date(d['u_data_inicio_prevista']), date(d['u_data_termino_previsto'])
    inv = money(d['total_costs'])
    meses = round(days(fim, ini) / 30.44, 1) if ini and fim and fim > ini else None
    tr = TRN.get(d['u_tech_review'])
    ip, pp, cp, size = porte(inv, meses, tr)
    bt = BT.get(d['u_budget_type'], 'Sem dado')
    DM.append({
        'id': d['number'], 't': d['short_description'].strip(), 'ws': ws, 'port': d['u_dti_portfolio'],
        'ano': int((fim or HOJE)[:4]),
        'delib': 'Sim' if d['u_prioritized'] == 'true' else 'Não',
        'ddelib': date(d['u_date_it_was_prioritized']), 'criada': date(d['opened_at']), 'fimdem': fim, 'dini': ini,
        'proj': None, 'pn': None, 'ini': None, 'fim': None, 'fase': None, 'grupo': None, 'sit': None,
        'status': STATUS.get(d['state'], d['state']), 'prev': None,
        'etapa': ETAPA.get(d['state'], d['state']), 'motivo': MOTIVO.get(d['state'], 'Sem motivo registrado'),
        'bt': bt, 'orc': bt.startswith('Previsto'), 'inv': inv, 'invsrc': 'demanda (custo total planejado)',
        'meses': meses, 'psrc': 'demanda (datas previstas)', 'tr': tr, 'ip': ip, 'pp': pp, 'cp': cp, 'size': size,
        'sap': is_sap(d['short_description']), 'ssrc': 'título (inferido)', 'app': '—',
        'tipo': TIPO.get(d['u_type'], '—'), 'cls': CLS.get(d['u_classification'], '—'),
    })

# ---------- etapas detalhadas (CSV de tarefas, opcional) ----------
TASKS = {}
if tasks_path:
    for t in read_csv(tasks_path):
        k = {c.strip().lower(): v for c, v in t.items()}
        if k.get('demanda') and date(k.get('prazo')):
            TASKS.setdefault(k['demanda'].strip(), {'delib': None, 't': []})['t'].append(
                [k.get('etapa', '').strip(), date(k['prazo']), k.get('status', '').strip()])

META = {
    'hoje': HOJE, 'dados_ate': DADOS_ATE,
    'csv': {'demandas': len(dem_rows), 'projetos': len(proj_rows), 'status': len(status_rows)},
    'abertas': abertas, 'link': {'pep': link['PEP'], 'titulo': link['título'], 'sem': link[None]},
    'etapas_n': len(TASKS), 'etapas_ext': None,
    'com_real': sum(1 for p in PJ if p['orc'] > 0),
}
out = {'TASKS': TASKS, 'PJ': PJ, 'DM': DM, 'CRS': [], 'RET': [], 'TAB': {}, 'CRX': [], 'META': META}
json.dump(out, open(out_path, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print(json.dumps(META, ensure_ascii=False))
print('PJ', len(PJ), 'DM', len(DM))
