"""Gera o painel novo a partir do HTML anterior e da base montada por build_data.py.

Uso: python3 build_html.py <html_anterior> <base.json> <saida.html>

O que muda em relação ao painel anterior:
- base de dados trocada pelos CSVs do ServiceNow (ver build_data.py);
- coruja removida (elemento, estilos, botão e animação);
- régua de risco usa o SPI como cor, que é o que o CSV traz;
- textos de fonte, data e método atualizados; nova seção "De onde vem cada dado";
- arquivo gravado em UTF-8.
"""
import json
import re
import sys

old_html, base_json, out_html = sys.argv[1:4]
h = open(old_html, encoding='utf-8').read()
D = json.load(open(base_json, encoding='utf-8'))
M = D['META']
hoje = M['hoje']
hoje_br = f'{hoje[8:10]}/{hoje[5:7]}/{hoje[0:4]}'


def rep(old, new, count=1):
    global h
    n = h.count(old)
    if n != count:
        raise SystemExit(f'esperava {count} ocorrência(s), achei {n}: {old[:80]!r}')
    h = h.replace(old, new)


def rex(pattern, new, flags=re.S):
    global h
    h2, n = re.subn(pattern, new, h, flags=flags)
    if n == 0:
        raise SystemExit(f'padrão não encontrado: {pattern[:80]!r}')
    h = h2


# ---------- dados ----------
rex(r'^const DATA=\{.*\};\s*$', lambda m: 'const DATA=' + json.dumps(D, ensure_ascii=False, separators=(',', ':')) + ';', flags=re.M)
rep("const PJ=DATA.PJ, DM=DATA.DM, CRS=DATA.CRS, RET=DATA.RET;", "const PJ=DATA.PJ, DM=DATA.DM, CRS=DATA.CRS, RET=DATA.RET, META=DATA.META;")
rep("const HOJE='2026-12-04';", f"const HOJE='{hoje}';")
rep("OUT:['Outras','Operação, Dados e Analytics, HTR, RTR e Arquitetura','#7D8A81']",
    "OUT:['Outras','Demais workstreams: Operação, Dados e Analytics, HTR, RTR, Arquitetura e outras','#7D8A81']")

# ---------- coruja: fora ----------
rex(r'/\* Coruja \*/\n(?:[#.](?:owl|bubble)[^\n]*\n)+', '')
rep(".sticky,.mctl,#owl,.bubble,.hud,.horizon{display:none!important}", ".sticky,.mctl,.hud,.horizon{display:none!important}")
rex(r'\s*<button class="mbtn" id="owlBtn".*?</button>', '')
rex(r'<div id="owl"[^>]*></div>\n<div class="bubble"[^>]*></div>\n', '')
rex(r'/\* ===== coruja autônoma ===== \*/.*?(?=\nfunction loop\()', '')
rep("if(!PAUSED){CLOCK+=dt;scene(CLOCK);owlTick(dt)}", "if(!PAUSED){CLOCK+=dt;scene(CLOCK)}")
rex(r"\n  else\{if\(owl\.mode==='perch'\).*?\n", "\n")
rep("  owlRetarget();\n", "")
rep("  owl.until=CLOCK+.6;\n}", "}")
rep("document.body.classList.add('present');hideBubble();owlFly('corner');", "document.body.classList.add('present');")
rep("if(document.fullscreenElement)document.exitFullscreen().catch(()=>{});owl.until=CLOCK+.6}", "if(document.fullscreenElement)document.exitFullscreen().catch(()=>{})}")
rex(r"owl\.target='scene';.*?\nowl\.until=6;\n", "")
rex(r"window\.addEventListener\('resize',\(\)=>\{if\(owl\.mode.*?\n", "")
h = h.replace(' data-perch', '').replace(" ${o.perch?'data-perch':''}", '').replace(" ${i===0?'data-perch':''}", '')
LEFT=[m.start() for m in re.finditer(r'owl|bubble|coruja|perch', re.sub(r'^const DATA=.*$', '', h, flags=re.M), re.I)]
print('sobras', [re.sub(r'^const DATA=.*$', '', h, flags=re.M)[i-60:i+40] for i in LEFT][:12])

# ---------- SPI: o CSV traz só a cor ----------
rep("if(p.spi>0&&p.spi<0.9)r.push([`SPI ${nf(p.spi,2)}, abaixo de 0,9`,2]);",
    "if(p.spic==='Vermelho')r.push(['SPI vermelho',2]);")
rep("<div><span>SPI</span>${p.spi?nf(p.spi,2):'Sem dado'}</div>", "<div><span>SPI (cor)</span>${esc(p.spic)}</div>")
rep("<tr><td>SPI abaixo de 0,9</td><td>2</td></tr>", "<tr><td>SPI vermelho no ServiceNow</td><td>2</td></tr>")
rep("SPI abaixo de 0,9 soma 2", "SPI vermelho soma 2")
rep("spi0=A.act.filter(p=>!p.spi).length", "spi0=A.act.filter(p=>!p.cpi).length")
rep("['SPI e CPI não preenchidos','A régua de risco perde dois critérios nesses projetos.',`${spi0} de ${A.act.length} ativos sem SPI`,'Atualização mensal de SPI e CPI no status report'],",
    "['SPI só como cor e CPI zerado','A régua de risco usa o semáforo do SPI, sem o valor; sem CPI, o critério de custo não pontua.',`${spi0} de ${A.act.length} ativos sem CPI`,'SPI numérico na exportação de projetos'],\n"
    "    ['Status report vazio na exportação','Sem resumo executivo, comentários de prazo, custo e escopo nem % planejado por semana.',`${META.csv.status} status reports`,'Exportação do status report com a última versão de cada projeto'],\n"
    "    ['Baseline fora da exportação','O desvio usa a baseline da exportação de 04/12/2026; projetos sem ela só contam como atrasados quando o fim planejado já passou.',`${META.baseline_ausente} ${pl(META.baseline_ausente,'projeto')} sem baseline`,'Fim planejado da baseline na exportação de projetos'],")

# ---------- drawer: mais contexto do projeto ----------
rep("<div><span>Concluído</span>${p.pct}%</div>",
    "<div><span>Concluído / planejado</span>${p.pct}% / ${p.plan}%</div><div><span>Status geral</span>${esc(p.st)}</div>")
rep("<div><span>Fim baseline</span>${fdt(p.fimbase)}</div>",
    "<div><span>Fim baseline</span>${p.fimbase?fdt(p.fimbase):'Sem dado'}</div>")
rep("<div><span>Demanda de origem</span>${esc(p.dem||'—')}</div>",
    "<div><span>Demanda de origem</span>${esc(p.dem||'—')}</div><div><span>PEP</span>${esc(p.pep||'—')}</div>")

# ---------- textos de fonte e data ----------
rep("<span>ServiceNow (TeamSpace2) · exportações de 04/12/2026</span>",
    f"<span>ServiceNow (TeamSpace2) · CSVs até {hoje_br}</span>")
rep("<footer><div class=\"wrap\"><span>Fonte: ServiceNow (TeamSpace2), exportações de 04/12/2026, e a planilha Demandas_x_Projetos.xlsx.</span>",
    f"<footer><div class=\"wrap\"><span>Fonte: ServiceNow (TeamSpace2), CSVs de demandas e projetos com registros até {hoje_br}. Baseline, orçamento PEP/OE e CRs vêm da exportação de 04/12/2026.</span>")
rep("<div class=\"card\"><h3>Fontes e recorte</h3><p>Exportações do ServiceNow (TeamSpace2) de 04/12/2026: demandas e projetos em JSON e PDF, mais a lista de projetos de todas as frentes. O painel usa os itens com término de 2026 a 2028: ${PJ.length} projetos e ${DM.length} itens de roadmap, em ${ORDER.length} frentes.</p><ul><li>Prazo é medido contra a baseline (fim planejado original).</li><li>Datas em horário de Brasília.</li><li>CR, DAS e deliberação vêm dos PDFs; ${PJ.filter(p=>p.cr==='Sem dado').length} projetos fora dos PDFs aparecem como \"Sem dado\".</li></ul></div>",
    "<div class=\"card\"><h3>Fontes e recorte</h3><p>CSVs do ServiceNow (TeamSpace2): ${nf(META.csv.demandas)} demandas e ${nf(META.csv.projetos)} projetos de todos os portfólios, com registros até ${fdt(HOJE)}. O painel usa os portfólios Industrial Papéis, Florestal, Papelão Ondulado, Industrial Celulose e Embalagem Sacos, com término de 2026 a 2028: ${PJ.length} projetos e ${DM.length} itens de roadmap, em ${ORDER.length} frentes.</p><ul><li>Prazo é medido contra a baseline (fim planejado original).</li><li>Deliberação: campo \"priorizada\" da demanda e a data da priorização.</li><li>CR e DAS vêm dos PDFs de 04/12/2026; ${PJ.filter(p=>p.cr==='Sem dado').length} projetos fora deles aparecem como \"Sem dado\".</li></ul></div>")
rep("<li>SPI e CPI iguais a zero são tratados como não preenchidos.</li>",
    "<li>CPI igual a zero é tratado como não preenchido. O SPI chega só como cor (verde, amarelo, vermelho).</li><li>Realizado = custo de trabalho (work cost) do projeto.</li>")
rep("Vêm da lista \"Solicitar mudança\" dos PDFs de projetos (PCR)", "Vêm da lista \"Solicitar mudança\" dos PDFs de projetos (PCR) de 04/12/2026; os CSVs não trazem CRs")
rep("<div class=\"card\"><h3>Encaminhamentos</h3>",
    "<div class=\"card src\"><h3>De onde vem cada dado</h3><table class=\"wt\">"
    "<tr><td>Projeto: fase, datas, custo, CPI, SPI (cor), % concluído</td><td>CSV de projetos</td></tr>"
    "<tr><td>Demanda: etapa, deliberação, investimento, Tech Review, tipo</td><td>CSV de demandas</td></tr>"
    "<tr><td>Ligação projeto e demanda</td><td>Base de 04/12; novos por PEP ou título</td></tr>"
    "<tr><td>Baseline (fim original)</td><td>Base de 04/12 (${PJ.length-META.baseline_ausente} de ${PJ.length})</td></tr>"
    "<tr><td>Orçamento PEP/OE</td><td>Base de 04/12 (${META.orc_herdado} projetos)</td></tr>"
    "<tr><td>CRs, DAS, retrocessos</td><td>PDFs de 04/12</td></tr>"
    "<tr><td>Previsão de virar projeto, itens fora do SPM</td><td>Planilha Demandas_x_Projetos (${META.planilha} itens fora do SPM)</td></tr>"
    "<tr><td>Status report</td><td>CSV veio vazio</td></tr>"
    "</table><p class=\"note\" style=\"margin-top:8px\">Demandas em aberto: ${META.abertas} no CSV, contra ${META.abertas_antes} na versão anterior, que só detalhava PTP e ATR.${META.novos.length?` Projeto novo no recorte: ${META.novos.join(', ')}.`:''}</p></div>\n"
    "  <div class=\"card\"><h3>Encaminhamentos</h3>")

# ---------- garantir UTF-8 declarado ----------
assert '<meta charset="utf-8">' in h
open(out_html, 'w', encoding='utf-8', newline='\n').write(h)
print('ok', len(h.encode('utf-8')), 'bytes')
