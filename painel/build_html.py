"""Gera o painel novo a partir do HTML anterior e da base montada por build_data.py.

Uso: python3 build_html.py <html_modelo> <base.json> <saida.html>

O HTML anterior entra só como modelo de layout e código: os dados embutidos nele
são descartados e trocados pela base montada a partir dos CSVs (build_data.py).
- coruja removida; aba de CRs removida (os CSVs não trazem CRs);
- prazo, custo e risco redefinidos com campos do CSV (fim planejado, SPI, % planejado, work cost);
- linha do tempo no Roadmap, com visão macro e detalhada e filtro de workstream;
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

# ---------- só CSV: régua de risco ----------
rep("if(p.desvio>=180)r.push(['Desvio de 180 dias ou mais',3]);else if(p.desvio>=60)r.push(['Desvio de 60 a 179 dias',2]);else if(p.desvio>0)r.push(['Desvio de até 59 dias',1]);",
    "if(p.desvio>=180)r.push(['Fim vencido há 180 dias ou mais',3]);else if(p.desvio>=60)r.push(['Fim vencido há 60 a 179 dias',2]);else if(p.desvio>0)r.push(['Fim vencido há até 59 dias',1]);")
rep("if(p.spi>0&&p.spi<0.9)r.push([`SPI ${nf(p.spi,2)}, abaixo de 0,9`,2]);", "if(p.spic==='Vermelho')r.push(['SPI vermelho',2]);")
rep("if(p.acima)r.push(['Planejado acima do orçamento',2]);", "if(p.acima)r.push(['Realizado acima do planejado',2]);")
rep("if(p.sit==='Ativo atrasado'&&p.cr==='Não')r.push(['Atrasado sem CR',2]);",
    "if(p.sit.startsWith('Ativo')&&p.plan-p.pct>=10)r.push([`Avanço ${p.plan-p.pct} p.p. abaixo do planejado`,2]);")
rep("p.exc=p.acima?(p.custo-p.orc):0;", "p.exc=p.acima?(p.real-p.orc):0;p.atr=p.sit.startsWith('Ativo')&&p.plan-p.pct>=10;")
rep(".replace('Planejado acima do orçamento','Acima do orçamento')", ".replace('Realizado acima do planejado','Realizado > planejado')")
rep("<p class=\"prose\">Pesos validados: ativo atrasado 3; desvio até 59 dias 1, de 60 a 179 dias 2, 180 ou mais 3; paralisado 3; SPI abaixo de 0,9 soma 2; CPI abaixo de 0,9 soma 1; acima do orçamento 2; atrasado sem CR 2.</p>",
    "<p class=\"prose\">Pesos: ativo atrasado 3; fim planejado vencido há até 59 dias 1, de 60 a 179 dias 2, 180 ou mais 3; paralisado 3; SPI vermelho 2; CPI abaixo de 0,9 soma 1; realizado acima do planejado 2; avanço 10 p.p. ou mais abaixo do planejado 2.</p>")

# ---------- só CSV: agregados (governança vira avanço) ----------
rep("  const semCR=lateAct.filter(p=>p.cr==='Não');\n  const comCR=lateAct.filter(p=>p.cr==='Sim');",
    "  const semCR=act.filter(p=>p.atr);\n  const comCR=act.filter(p=>!p.atr);")

# ---------- só CSV: síntese ----------
rex(r"passaram da baseline e <b>\$\{A\.lateAct\.length\} seguem ativos e atrasados</b>, \$\{A\.semCR\.length\} deles sem CR registrada\.",
    "estão atrasados (fim planejado vencido ou SPI vermelho) e <b>${A.lateAct.length} seguem ativos e atrasados</b>; ${A.semCR.length} ativos estão com avanço 10 p.p. ou mais abaixo do planejado.")
rep("com desvio médio de +${Math.round(sum(l,p=>Math.max(p.desvio,0))/l.length)} dias contra a baseline.`)}",
    "entre fim planejado vencido e SPI vermelho.`)}")
rep("L.push(`<b>${A.late.length} ${pl(A.late.length,'projeto')} passaram da baseline</b>, com desvio médio de +${Math.round(A.desvioMed)} dias.`);",
    "L.push(`<b>${A.late.length} ${pl(A.late.length,'projeto está atrasado','projetos estão atrasados')}</b>: fim planejado vencido ou SPI vermelho.`);")
rex(r"if\(top\)L\.push\(`O maior desvio em andamento é <b>\$\{esc\(short\(top\.n,60\)\)\}</b>, \+\$\{top\.desvio\} dias\. .*?`\);",
    "if(top&&top.desvio>0)L.push(`O fim planejado mais vencido é de <b>${esc(short(top.n,60))}</b>, há ${top.desvio} dias e ainda ativo. ${A.semCR.length?`<b>${A.semCR.length} ${pl(A.semCR.length,'projeto ativo','projetos ativos')}</b> ${A.semCR.length===1?'está':'estão'} 10 p.p. ou mais abaixo do avanço planejado.`:'Nenhum projeto ativo está 10 p.p. abaixo do avanço planejado.'}`);")
rex(r"if\(A\.withOrc\.length\)L\.push\(A\.acima\.length\?`.*?`\);",
    "if(A.withOrc.length)L.push(A.acima.length?`<b>${A.acima.length} de ${A.withOrc.length} projetos com custo realizado já passaram do planejado</b>, ${mi(A.exc)} acima somados.`:`Nenhum dos ${A.withOrc.length} projetos com custo realizado passou do planejado.`);")
rep("passaram da baseline; ${A.lateAct.length} ainda estão em andamento e atrasados`", "estão atrasados; ${A.lateAct.length} ainda estão em andamento`")
rep("s:`${A.semCR.length} sem CR · ${A.par.length} ${pl(A.par.length,'paralisado')}`", "s:`${A.semCR.length} abaixo do avanço planejado · ${A.par.length} ${pl(A.par.length,'paralisado')}`")

# ---------- só CSV: semáforo ----------
rep("const cuK=!A.withOrc.length?'na':", "const cuK=!A.withOrc.length?'na':")
rep("  const crKnown=A.lateAct.filter(p=>p.cr!=='Sem dado');\n  const gv=crKnown.length?A.comCR.length/crKnown.length:null;",
    "  const crKnown=A.act;\n  const gv=A.act.length?A.semCR.length/A.act.length:null;")
rep("const gvK=!A.lateAct.length?'ok':gv==null?'na':gv>=.7?'ok':gv>=.4?'warn':'bad';",
    "const gvK=gv==null?'na':gv<=.1?'ok':gv<=.25?'warn':'bad';")
rep("stc(cuK,cuK==='na'?'Sem orçamento':`${A.acima.length} de ${A.withOrc.length}`,cuK==='na'?'no sistema':'acima'),",
    "stc(cuK,cuK==='na'?'Sem realizado':`${A.acima.length} de ${A.withOrc.length}`,cuK==='na'?'lançado':'acima'),")
rep("stc(gvK,!A.lateAct.length?'Sem atrasos':gv==null?'CR sem dado':`${A.comCR.length} de ${crKnown.length}`,!A.lateAct.length?'ativos':gv==null?'':'com CR'),",
    "stc(gvK,gv==null?'Sem ativos':`${A.semCR.length} de ${A.act.length}`,gv==null?'':'abaixo do plano'),")
rep("<th>Custo</th><th>Governança</th>", "<th>Custo</th><th>Avanço</th>")
rep("Custo: acima do orçamento, nenhum e até 20%. Governança: atrasos ativos com CR, 70% ou mais e 40% ou mais.",
    "Custo: realizado acima do planejado, nenhum e até 20%. Avanço: ativos 10 p.p. ou mais abaixo do planejado, até 10% e até 25%.")
rep("Prazo: ativos atrasados até 25% saudável", "Prazo: ativos atrasados (fim vencido ou SPI vermelho) até 25% saudável")

# ---------- só CSV: encaminhamentos ----------
rep("card({tag:'Prazo · governança',c:'var(--red)',n:semCR.length,h:'Formalizar o replanejamento dos atrasos sem CR',p:'Pedir CR ou novo plano com data; sem isso a baseline deixa de valer como compromisso.',li:li(semCR,p=>short(p.n,40),p=>`+${p.desvio} d`),go:'pra',gol:'Ver carteira e prazo'}),",
    "card({tag:'Prazo · avanço',c:'var(--red)',n:semCR.length,h:'Recuperar os projetos com avanço abaixo do planejado',p:'Pedir ao gerente um plano de recuperação ou uma nova data; o % planejado já passou do realizado em 10 p.p. ou mais.',li:li(semCR.slice().sort((a,b)=>(b.plan-b.pct)-(a.plan-a.pct)),p=>short(p.n,40),p=>`${p.pct}% de ${p.plan}%`),go:'pra',gol:'Ver carteira e prazo'}),")
rep("card({tag:'Custo',c:'#B08600',n:ac.length,h:'Revalidar o orçamento dos projetos planejados acima dele',p:A.withOrc.length?`${mi(A.exc)} de excesso somado, entre ${A.withOrc.length} projetos com orçamento.`:'Sem orçamento no sistema para as frentes selecionadas.',",
    "card({tag:'Custo',c:'#B08600',n:ac.length,h:'Revisar os projetos com realizado acima do planejado',p:A.withOrc.length?`${mi(A.exc)} acima do planejado, somados, entre ${A.withOrc.length} projetos com realizado lançado.`:'Nenhum projeto com custo realizado lançado nas frentes selecionadas.',")

# ---------- só CSV: diagnóstico ----------
rep("bs:'passaram da baseline',", "bs:'atrasados',")
rep("`${A.late.length} ${pl(A.late.length,'projeto passou','projetos passaram')} da baseline`", "`${A.late.length} ${pl(A.late.length,'projeto está atrasado','projetos estão atrasados')}`")
rep("ev:`${A.lateAct.length} de ${A.act.length} projetos em andamento estão atrasados, com desvio médio de +${Math.round(A.desvioMed)} dias.`,",
    "ev:`${A.lateAct.length} de ${A.act.length} projetos em andamento estão atrasados: ${A.lateAct.filter(p=>p.desvio>0).length} com o fim planejado já vencido e ${A.lateAct.filter(p=>p.desvio===0).length} com SPI vermelho.`,")
rep("ca:'Baselines aprovadas sem folga e dependências entre projetos (SMART, fornecedores) que empurram as entregas.',",
    "ca:'Datas aprovadas sem folga e dependências entre projetos e fornecedores que empurram as entregas.',")
rep("re:'Revisar com cada gerente os atrasos acima de 60 dias e pedir data realista com marcos trimestrais.',go:'pra'",
    "re:'Revisar com cada gerente os projetos com fim vencido e atualizar a data no ServiceNow, com marcos trimestrais.',go:'pra'")
rex(r"  // 2 governança\n.*?  // 5 custo\n", r"""  // 2 avanço
  const gr=A.act.length?A.semCR.length/A.act.length:0;
  F.push({sv:!A.act.length?'na':gr<=.1?'ok':gr<=.25?'warn':'bad',big:A.semCR.length,bs:'abaixo do planejado',
    h:'O avanço real está atrás do planejado',
    ev:`${A.semCR.length} de ${A.act.length} projetos ativos estão 10 p.p. ou mais abaixo do % planejado.`,
    ca:'O cronograma não foi replanejado ou o % concluído não está sendo atualizado pelo gerente.',
    re:'Atualizar % concluído toda semana e replanejar os projetos que seguem 10 p.p. abaixo por dois ciclos.',go:'pra',gol:'Ver lista de risco'});
  // 3 SPI e CPI
  const spR=A.act.filter(p=>p.spic==='Vermelho').length, cpR=A.act.filter(p=>p.cpic==='Vermelho').length;
  F.push({sv:!A.act.length?'na':spR/A.act.length<=.1?'ok':spR/A.act.length<=.25?'warn':'bad',big:spR,bs:'ativos com SPI vermelho',
    h:'O semáforo do próprio ServiceNow aponta prazo em risco',
    ev:`${spR} de ${A.act.length} projetos ativos com SPI vermelho e ${cpR} com CPI vermelho.`,
    ca:'Entregas atrasadas em relação ao cronograma do projeto, ou cronograma desatualizado.',
    re:'Levar os SPIs vermelhos ao comitê mensal com a causa e a ação de cada um.',go:'pra',gol:'Ver lista de risco'});
  // 5 custo
""")
rex(r"  const cr_cus=X\.filter\(c=>c\.mot==='Custo e suplementação de verba'\)\.length;\n", "")
rep("bs:'acima do orçamento',\n    h:A.withOrc.length?`${A.acima.length} projetos estão planejados acima do orçamento aprovado`:'Sem orçamento registrado nas frentes selecionadas',",
    "bs:'realizado acima do planejado',\n    h:A.withOrc.length?`${A.acima.length} projetos já gastaram mais do que o planejado`:'Nenhum projeto com custo realizado nas frentes selecionadas',")
rep("ev:A.withOrc.length?`${mi(A.exc)} de excesso somado. ${cr_cus} CRs pediram suplementação de verba ou mudança de custo.`:'O orçamento PEP/OE só existe no sistema para PTP e ATR.',",
    "ev:A.withOrc.length?`${mi(A.exc)} acima do planejado, somados, entre ${A.withOrc.length} projetos com realizado lançado.`:'O custo realizado (work cost) só está lançado em parte dos projetos.',")
rep("ca:'O planejado (CAPEX + OPEX) foi atualizado, mas o orçamento PEP/OE não acompanhou as mudanças.',",
    "ca:'Escopo cresceu ou o planejado (CAPEX + OPEX) não foi atualizado depois das mudanças.',")
rep("re:'Revalidar o orçamento antes do próximo ciclo; suplementação só com CR de custo aprovada.',",
    "re:'Revisar o planejado com o gerente e formalizar a suplementação antes de novos gastos.',")
# concentração: CRs -> avanço
rep("const crp=C.filter(p=>p.ncr>0).sort((a,b)=>b.ncr-a.ncr),c3=sum(crp.slice(0,3),p=>p.ncr);",
    "const crp=A.act.filter(p=>p.atr).sort((a,b)=>(b.plan-b.pct)-(a.plan-a.pct)),c3=sum(crp.slice(0,3),p=>p.plan-p.pct),ct=sum(crp,p=>p.plan-p.pct);")
rep("cc('Pedidos de mudança',pct(c3,X.length)+'%',`das ${X.length} CRs estão em 3 projetos`,crp.slice(0,3).map(p=>`<li class=\"click\" data-pj=\"${p.id}\" tabindex=\"0\">${esc(short(p.n,38))} <span>${p.ncr} CRs</span></li>`).join('')||'<li>Nenhum</li>')+",
    "cc('Avanço abaixo do planejado',pct(c3,ct)+'%',`dos ${ct} p.p. de atraso de avanço estão em 3 projetos`,crp.slice(0,3).map(p=>`<li class=\"click\" data-pj=\"${p.id}\" tabindex=\"0\">${esc(short(p.n,38))} <span>${p.pct}% de ${p.plan}%</span></li>`).join('')||'<li>Nenhum</li>')+")
rep("const la=A.lateAct.slice().sort((a,b)=>b.desvio-a.desvio),dt=sum(la,p=>Math.max(p.desvio,0)),d3=sum(la.slice(0,3),p=>Math.max(p.desvio,0));",
    "const la=A.lateAct.filter(p=>p.desvio>0).sort((a,b)=>b.desvio-a.desvio),dt=sum(la,p=>Math.max(p.desvio,0)),d3=sum(la.slice(0,3),p=>Math.max(p.desvio,0));")
rep("cc('Dias de atraso em andamento',", "cc('Dias com o fim vencido',")
# lacunas: só o que falta nos CSVs
rex(r"  const L=\[\n    \['CR sem data.*?\n  \];\n  \$\('dgG'\)",
    r"""  const L=[
    ['Sem baseline na exportação','Não dá para medir o desvio contra a data original; o atraso usa o fim planejado atual e o SPI.',`${C.length} projetos`,'Fim planejado da baseline na exportação de projetos'],
    ['SPI só como cor','A régua de risco usa o semáforo do SPI, sem o valor.',`${A.act.length} ativos`,'SPI numérico na exportação de projetos'],
    ['Sem orçamento PEP/OE','O custo compara realizado com planejado, só nos projetos com realizado lançado.',`${C.filter(p=>p.orc>0).length} de ${C.length} com realizado`,'Orçamento total PEP/OE na exportação'],
    ['Sem pedidos de mudança (CR)','Não dá para ver quanto cada projeto mudou de prazo, custo ou escopo.','0 CRs nos CSVs','Exportação da tabela de CRs (PCR) com data, categoria e impacto'],
    ['Sem vínculo projeto e demanda','A ligação foi feita pelo PEP ou pelo título.',`${META.link.sem} ${pl(META.link.sem,'projeto')} sem demanda achada`,'Número da demanda de origem na exportação de projetos'],
    ['Sem tarefas das etapas da demanda','A visão detalhada da linha do tempo fica vazia.',`${META.etapas_n} demandas com etapas`,'Exportação das tarefas da demanda (etapa, prazo, status)'],
    ['Status report vazio','Sem resumo executivo nem comentários de prazo, custo e escopo.',`${META.csv.status} status reports`,'Exportação do status report com a última versão de cada projeto'],
  ];
  $('dgG')""")

# ---------- só CSV: carteira e prazo ----------
rep("${A.act.length} em andamento e ${W.length} já precisaram de pelo menos uma CR`", "${A.act.length} em andamento e ${A.lateAct.length} deles atrasados`")
rex(r"  const Rp=RET\.filter\(r=>r\.tipo==='Projeto'&&inWs\(r\.ws\)\),Rc=\{\};.*?\n(?=\}\n)",
    r"""  const cores=['Verde','Amarelo','Vermelho','Azul','Sem dado'],cc2={Verde:'#2E9A5E',Amarelo:'#D9A21B',Vermelho:'#C93A2B',Azul:'#2E6FA8','Sem dado':'#AEB9B1'};
  const act=C.filter(p=>p.sit.startsWith('Ativo'));
  $('pjRet').innerHTML=hbars([['SPI','spic'],['CPI','cpic'],['Status geral','st']].map(([l,k])=>({label:l,segs:cores.map(c=>{const v=act.filter(p=>(p[k]||'Sem dado')===c||(c==='Sem dado'&&/Sem/.test(p[k]||''))).length;return [v,cc2[c],`<b>${l} ${c.toLowerCase()}</b>: ${v} ${pl(v,'projeto ativo','projetos ativos')}`]}),value:act.length})),{lw:110})+`<div class="legend" style="margin-top:12px">${legend(cores.map(c=>[c,cc2[c]]))}</div>`;
""")
rep("<span class=\"l\">Retrocessos de projetos registrados nas anotações</span><div id=\"pjRet\"></div><p class=\"note\" style=\"margin-top:12px\">A exportação não traz histórico de fases; os retrocessos vêm das anotações e a cobertura é parcial.</p>",
    "<span class=\"l\">Semáforos do ServiceNow nos projetos ativos</span><div id=\"pjRet\"></div><p class=\"note\" style=\"margin-top:12px\">Cores como vêm no CSV de projetos (SPI, CPI e status geral).</p>")
rep("<span class=\"eyebrow\">Prazo contra a baseline</span>", "<span class=\"eyebrow\">Prazo contra o fim planejado</span>")
rex(r"\$\('praH'\)\.textContent=A\.late\.length\?`.*?`:'[^']*';",
    "$('praH').textContent=A.late.length?`${A.late.length} projetos estão atrasados; ${A.lateAct.length} ainda em andamento, ${A.lateAct.filter(p=>p.desvio>0).length} deles com o fim planejado já vencido`:'Nenhum projeto atrasado nas frentes selecionadas';")
rep("Desvio dos projetos ativos, em dias contra a baseline", "Dias com o fim planejado vencido, projetos ativos")
rep("Sem atraso = projeto que não passou da baseline (ativo ou concluído). % com CR usa só os projetos com dado de CR.",
    "Sem atraso = fim planejado não vencido e SPI que não está vermelho (ativo ou concluído).")
rep("<th class=\"r\">Desvio</th><th>CR</th><th>Por que pontua</th>", "<th class=\"r\">Fim vencido</th><th class=\"r\">Avanço</th><th>Por que pontua</th>")
rep("<td class=\"r\">${p.desvio>0?'+':''}${p.desvio} d</td><td>${esc(p.cr)}</td>", "<td class=\"r\">${p.desvio>0?'+'+p.desvio+' d':'—'}</td><td class=\"r\">${p.pct}% de ${p.plan}%</td>")

# ---------- só CSV: custo ----------
rep("kpi({l:'Acima do orçamento',v:A.acima.length,u:A.withOrc.length?`de ${A.withOrc.length}`:'',s:A.withOrc.length?`${mi(A.exc)} de excesso somado`:'Sem orçamento no sistema para estas frentes',",
    "kpi({l:'Realizado acima do planejado',v:A.acima.length,u:A.withOrc.length?`de ${A.withOrc.length}`:'',s:A.withOrc.length?`${mi(A.exc)} acima, somados`:'Sem custo realizado lançado nestas frentes',")
rep("<span class=\"eyebrow\">Orçamento</span><h2 id=\"obH\"></h2>\n      <p class=\"prose\">Orçamento total (PEP/OE) existe no sistema só para os projetos de PTP e ATR. Nas outras frentes o critério não pontua.</p>",
    "<span class=\"eyebrow\">Realizado</span><h2 id=\"obH\"></h2>\n      <p class=\"prose\">Compara o custo realizado (work cost) com o planejado (CAPEX + OPEX), nos projetos que já têm realizado lançado no ServiceNow.</p>")
rep("<span class=\"l\">Excesso do custo planejado sobre o orçamento, por projeto</span>", "<span class=\"l\">Realizado acima do planejado, por projeto</span>")
rep("Clique no nome para ver orçamento, planejado e risco.", "Clique no nome para ver planejado, realizado e risco.")
rex(r"\$\('obH'\)\.textContent=A\.withOrc\.length\?.*?;\n",
    "$('obH').textContent=A.withOrc.length?(ac.length?`${ac.length} de ${A.withOrc.length} projetos com realizado lançado já passaram do planejado, ${mi(A.exc)} somados`:`Nenhum dos ${A.withOrc.length} projetos com realizado lançado passou do planejado`):'Nenhum projeto com custo realizado lançado nas frentes selecionadas';\n")
rep("`<b>${esc(short(p.n,60))}</b><br>Orçamento ${brl(p.orc)} · planejado ${brl(p.custo)}`]],value:`+${brl(p.exc)} · ${p.orc?'+'+nf((p.custo/p.orc-1)*100)+'%':''}`",
    "`<b>${esc(short(p.n,60))}</b><br>Planejado ${brl(p.orc)} · realizado ${brl(p.real)}`]],value:`+${brl(p.exc)} · ${p.orc?'+'+nf((p.real/p.orc-1)*100)+'%':''}`")

# ---------- só CSV: demandas (sem retrocessos) ----------
rex(r'  <div class="block" data-ch="Retrocessos de demandas">.*?\n  </div>\n(?=  <div class="block" data-ch="Lista de demandas">)', '')
rex(r"  const Rt=RET\.filter\(r=>r\.tipo==='Demanda'.*?\n", "")
rex(r"  \$\('ret'\)\.innerHTML=Rt\.length.*?\n", "")

# ---------- só CSV: aba de CRs sai ----------
rex(r'\s*<button class="tab" role="tab" id="tab-pjs".*?</button>', '')
rex(r'<!-- 05 MUDANÇAS \(CR\) -->\n<section class="panel" id="pjs".*?</section>\n', lambda m: '<div hidden aria-hidden="true">' + ''.join(f'<div id="{i}"></div>' for i in re.findall(r'id="([^"]+)"', m.group(0)) if i != 'pjs') + '</div>\n')
rep("const TABS=['sin','diag','pra','cus','pjs','dem','road','pre'];", "const TABS=['sin','diag','pra','cus','dem','road','pre'];")
rep("pjs:renderPjs,", "")
for a_, b_ in [('<span class="n">06</span>Demandas', '<span class="n">05</span>Demandas'), ('<span class="n">07</span>Roadmap', '<span class="n">06</span>Roadmap'), ('<span class="n">08</span>Método', '<span class="n">07</span>Método'),
               ('<span class="eyebrow">06 · Demandas</span>', '<span class="eyebrow">05 · Demandas</span>'), ('<span class="eyebrow">07 · Roadmap por porte</span>', '<span class="eyebrow">06 · Roadmap por porte</span>'), ('<span class="eyebrow">08 · Como calculamos</span>', '<span class="eyebrow">07 · Como calculamos</span>'),
               ('<!-- 06 DEMANDAS -->', '<!-- 05 DEMANDAS -->'), ('<!-- 07 ROADMAP -->', '<!-- 06 ROADMAP -->'), ('<!-- 08 PREMISSAS -->', '<!-- 07 PREMISSAS -->')]:
    rep(a_, b_)

# ---------- drawer do projeto ----------
rep("<div><span>Concluído</span>${p.pct}%</div>",
    "<div><span>Concluído / planejado</span>${p.pct}% / ${p.plan}%</div><div><span>Status geral</span>${esc(p.st)}</div>")
rep("<div><span>Fim baseline</span>${fdt(p.fimbase)}</div><div><span>Fim planejado atual</span>${fdt(p.fim)}</div><div><span>Desvio</span>${p.desvio>0?'+':''}${p.desvio} dias</div>",
    "<div><span>Fim planejado</span>${fdt(p.fim)}</div><div><span>Fim vencido há</span>${p.desvio>0?p.desvio+' dias':'—'}</div>")
rep("<div><span>Orçamento PEP/OE</span>${p.orc?brl(p.orc):'Sem dado'}</div><div><span>SPI</span>${p.spi?nf(p.spi,2):'Sem dado'}</div><div><span>CPI</span>${p.cpi?nf(p.cpi,2):'Sem dado'}</div>",
    "<div><span>Realizado (work cost)</span>${p.real?brl(p.real):'Não lançado'}</div><div><span>SPI (cor)</span>${esc(p.spic)}</div><div><span>CPI</span>${p.cpi?nf(p.cpi,2):'Sem dado'} (${esc(p.cpic)})</div>")
rex(r"<div><h4>Governança</h4><div class=\"kv\"><div><span>Teve CR\?</span>.*?<div><span>Tech Review</span>",
    "<div><h4>Classificação</h4><div class=\"kv\"><div><span>Tech Review</span>")
rep("<div><span>Demanda de origem</span>${esc(p.dem||'—')}</div>",
    "<div><span>Demanda de origem</span>${esc(p.dem||'—')}${p.link?` (por ${esc(p.link)})`:''}</div><div><span>PEP</span>${esc(p.pep||'—')}</div><div><span>Tipo de orçamento</span>${esc(p.bt)}</div>")

# ---------- só CSV: restos de CR no código ----------
rep("  const known=C.filter(p=>p.cr!=='Sem dado');\n  const pct=(a,b)=>", "  const pct=(a,b)=>")
rep(",sd=C.filter(p=>p.cr==='Sem dado').length;", ";")
rep("const C=CORE(),A=agg(C);const known=C.filter(p=>p.cr!=='Sem dado');const W=known.filter(p=>p.ncr>0);", "const C=CORE(),A=agg(C);")
rep("const kn=g.ps.filter(p=>p.cr!=='Sem dado');g.kn=kn.length;g.cr=kn.filter(p=>p.ncr>0).length;",
    "const kn=g.ps.filter(p=>p.sit!=='Cancelado');g.kn=kn.length;g.cr=kn.filter(p=>p.plan-p.pct<10).length;")
rep('aria-label="Projetos sem atraso e com CR por frente, com previsão de 80%"', 'aria-label="Projetos sem atraso e no avanço planejado por frente, com previsão de 80%"')
rep("${g.cr} de ${g.kn} com CR (", "${g.cr} de ${g.kn} no avanço planejado (")
rep(">CR sem dado</text>", ">sem dado</text>")
rep("['% com CR',B]", "['% no avanço planejado (menos de 10 p.p. abaixo)',B]")
i_=h.index('\nfunction renderPjs(){'); j_=h.index('\nfunction renderDem(){'); h=h[:i_]+'\n'+h[j_:]
rep('fill="#3E5045">baseline</text>', 'fill="#3E5045">fim planejado</text>')
rep('<span class="l">Projetos no prazo e no orçamento</span>', '<span class="l">Projetos no prazo e no avanço planejado</span>')
# ---------- textos de fonte e data ----------
rep("<span>ServiceNow (TeamSpace2) · exportações de 04/12/2026</span>",
    f"<span>ServiceNow (TeamSpace2) · CSVs até {hoje_br}</span>")
rep("<footer><div class=\"wrap\"><span>Fonte: ServiceNow (TeamSpace2), exportações de 04/12/2026, e a planilha Demandas_x_Projetos.xlsx.</span>",
    f"<footer><div class=\"wrap\"><span>Fonte: somente os CSVs do ServiceNow (TeamSpace2) de demandas e projetos, com registros até {hoje_br}.</span>")
rex(r"\$\('prem'\)\.innerHTML=`.*?`;\n\}", r"""$('prem').innerHTML=`
  <div class="card"><h3>Fontes e recorte</h3><p>Somente os CSVs do ServiceNow (TeamSpace2): ${nf(META.csv.demandas)} demandas e ${nf(META.csv.projetos)} projetos de todos os portfólios, com registros até ${fdt(HOJE)}. O CSV de status report veio vazio. O painel usa os portfólios Industrial Papéis, Florestal, Papelão Ondulado, Industrial Celulose e Embalagem Sacos, com término de 2026 a 2028: ${PJ.length} projetos e ${DM.length} itens de roadmap, em ${ORDER.length} frentes.</p><ul><li>Hoje = data do registro mais recente nos CSVs (${fdt(HOJE)}).</li><li>Deliberação: campo "priorizada" da demanda e a data da priorização.</li><li>Projeto e demanda ligados pelo PEP (${META.link.pep}) ou pelo título (${META.link.titulo}); ${META.link.sem} sem demanda achada.</li></ul></div>
  <div class="card"><h3>Prazo</h3><p>Os CSVs não trazem baseline. Projeto atrasado é o ativo com o fim planejado já vencido ou com SPI vermelho; concluído com atraso é o que fechou com SPI vermelho.</p><ul><li>"Fim vencido há" conta os dias entre o fim planejado e hoje, só nos ativos.</li><li>Avanço: % concluído contra % planejado do próprio projeto.</li></ul></div>
  <div class="card"><h3>Custo</h3><p>Custo planejado = CAPEX + OPEX do projeto. Realizado = custo de trabalho (work cost). "Acima do planejado" compara os dois nos ${META.com_real} projetos que já têm realizado lançado.</p><ul><li>Estudos entram nos indicadores (${PJ.filter(p=>p.grupo==='Estudo').length} no recorte). Só os cancelados ficam fora.</li><li>CPI igual a zero é tratado como não preenchido. O SPI chega só como cor.</li></ul></div>
  <div class="card"><h3>Régua de risco</h3><table class="wt"><tr><td>Ativo atrasado</td><td>3</td></tr><tr><td>Fim vencido há até 59 dias / 60 a 179 / 180 ou mais</td><td>1 / 2 / 3</td></tr><tr><td>Paralisado</td><td>3</td></tr><tr><td>SPI vermelho</td><td>2</td></tr><tr><td>CPI abaixo de 0,9</td><td>1</td></tr><tr><td>Realizado acima do planejado</td><td>2</td></tr><tr><td>Avanço 10 p.p. ou mais abaixo do planejado</td><td>2</td></tr></table><p class="note" style="margin-top:8px">Risco alto, no semáforo: 6 pontos ou mais.</p></div>
  <div class="card"><h3>Régua de porte</h3><p>Três critérios, de 1 a 3 pontos cada:</p><ul><li>Investimento: até R$ 300 mil, até R$ 1,8 mi, acima.</li><li>Prazo: até 6 meses, até 12 meses, acima.</li><li>Complexidade pelo Tech Review: Fast Track 1; Simplificado ou Estudo 2; Padrão 3.</li></ul><p style="margin-top:6px">Soma 3 a 4 é P, 5 a 6 é M, 7 a 9 é G. Critério sem dado conta 2 pontos (marcado 2*).</p></div>
  <div class="card"><h3>Semáforo por frente</h3><ul><li>Prazo: ativos atrasados sobre ativos. Até 25% saudável, até 50% atenção, acima crítico.</li><li>Risco: ativos com 6 pontos ou mais. Até 10%, até 25%, acima.</li><li>Custo: realizado acima do planejado sobre projetos com realizado. Nenhum, até 20%, acima.</li><li>Avanço: ativos 10 p.p. ou mais abaixo do planejado. Até 10%, até 25%, acima.</li></ul></div>
  <div class="card"><h3>Linha do tempo</h3><p>Visão macro: demanda da abertura ao início previsto do projeto; projeto do início ao fim planejado. Visão detalhada: precisa do CSV de tarefas da demanda (colunas demanda, etapa, prazo, status), que ainda não veio na exportação.</p></div>
  <div class="card"><h3>Encaminhamentos</h3><p>Os cartões "Para deliberação" são sugestões derivadas da base, não decisões tomadas. Listam até três casos de maior peso.</p></div>`;
}""")

# ---------- Roadmap: linha do tempo no estilo do Gantt macro ----------
rep(".forest{position:relative}", """.gt-wrap{overflow-x:auto}
.gt-wrap svg{display:block}
.gt-wrap .gr{cursor:pointer}
.gt-wrap .gr:hover .hl{fill:#F3F6F1}
.gt-wrap .gr:focus{outline:none}
.gt-wrap .gr:focus-visible .hl{fill:var(--green-soft);stroke:var(--kraft);stroke-width:2}
.legend i.gt-sw{width:26px;height:10px;border-radius:2px;display:inline-block;vertical-align:-1px;background:var(--c,#36557F)}
.legend i.gt-ok{background:repeating-linear-gradient(135deg,#8ED3A8 0 2px,#fff 2px 5px);border:1px solid #2E9E5B}
.legend i.gt-late{background:repeating-linear-gradient(135deg,#F3A5A8 0 2px,#fff 2px 5px);border:1px solid #D6282F}
.legend i.gt-none{background:repeating-linear-gradient(135deg,#C5CCD5 0 2px,#fff 2px 5px);border:1px solid #A9B1BC}
.legend i.gt-dash{width:22px;height:0;border-radius:0;background:none;border-top:2px dashed #13241B;display:inline-block;vertical-align:3px}
.forest{position:relative}""")
rep("""  <div class="block" data-ch="Porte por frente">""", """  <div class="block" data-ch="Linha do tempo">
    <div class="bh"><span class="eyebrow">Linha do tempo</span><h2 class="wide" id="gtH">Demanda e projeto na mesma barra</h2>
      <p class="prose" id="gtP"></p></div>
    <div class="card box">
      <div class="gt-ctl">
        <div class="seg" id="gtView" role="group" aria-label="Visão da linha do tempo"><button aria-pressed="true" data-v="mac">Visão macro</button><button aria-pressed="false" data-v="det">Visão detalhada (etapas)</button></div>
        <div class="seg" id="gtScope" role="group" aria-label="Itens na linha do tempo"><button aria-pressed="true" data-s="open">Em aberto</button><button aria-pressed="false" data-s="all">Inclui concluídos</button></div>
      </div>
      <div class="gt-ws"><span class="lab" id="gtWsL">Workstream</span><div class="chips" id="gtWs" role="group" aria-labelledby="gtWsL"></div></div>
      <div class="legend" id="gtL" style="margin:4px 0 10px"></div>
      <p class="note" id="gtN" hidden></p>
      <div class="gt-wrap" id="gantt"></div>
      <button class="more" id="gtMore" type="button" hidden></button>
    </div>
  </div>
  <div class="block" data-ch="Porte por frente">""")
rep(".gt-wrap{overflow-x:auto}", """.gt-ctl{display:flex;gap:10px;flex-wrap:wrap;align-items:center;justify-content:space-between;margin-bottom:12px}
.gt-ws{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:12px}
.gt-ws .lab{font-family:var(--mono);font-size:.7rem;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
.gt-ws .chip[disabled]{opacity:.45;cursor:default}
.gt-wrap{overflow-x:auto}""")
rep("let RD_SIZE=null, RD_KIND='all', RD_OPEN=false;", r"""let RD_SIZE=null, RD_KIND='all', RD_OPEN=false, GT_SCOPE='open', GT_OPEN=false, GT_VIEW='mac', GT_WS=null;
/* ===== linha do tempo (estilo Gantt: visão macro e detalhada) ===== */
const GT_CAP=25;
const tms=d=>d?Date.parse(d+'T12:00:00'):null;
const mesesBr=(a,b)=>nf((b-a)/864e5/30.44,1);
const MNB=['jan','fev','mar','abr','mai','jun','jul','ago','set','out','nov','dez'];
const TASKS=DATA.TASKS||{};
const ESHORT={'Detalhamento de arquitetura':'Det. arquitetura','Comitê de arquitetura':'Com. arquitetura','Validação financeira':'Valid. financeira','Governança de TI':'Gov. TI','Gov. Financeira':'Gov. financeira'};
function gtTasks(r){
  const T=TASKS[r.id];if(!T)return null;
  const today=tms(HOJE);
  const t=T.t.map(([e,pz,st])=>({e,t:tms(pz),st,venc:tms(pz)<today&&st!=='Encerrado'}));
  const t0=t[0].t, conc=t.find(x=>/^Conclus/.test(x.e))||t[t.length-1];
  let lastClosed=null;for(const x of t){if(x.st==='Encerrado')lastClosed=x;else break}
  return {t,t0,tc:Math.max(conc.t,t0),conc,atual:t.find(x=>x.st!=='Encerrado')||null,delib:T.delib};
}
function gtRow(r){
  const p=r.proj?PJ.find(x=>x.id===r.proj):null;
  if(p){
    const a=tms(r.criada), c=tms(p.ini), b=tms(p.fim);
    return {kind:'p',p,a:a&&c&&a<c?a:null,c,b,label:p.fase,venc:false,late:p.sit==='Ativo atrasado',done:/Concluído|Cancelado/.test(p.sit),deliv:r.delib==='Sim'};
  }
  const k=gtTasks(r);
  if(k){const at=k.atual;return {kind:'d',k,a:k.t0,c:k.tc,b:tms(r.fimdem),label:at?at.e:'Concluída',venc:!!(at&&at.venc),deliv:r.delib==='Sim'||!!k.delib,src:'etapas'}}
  const a=tms(r.criada), c=tms(r.dini), b=tms(r.fimdem);
  const ok=a&&c&&c>=a;
  return {kind:'d',a:ok?a:(a||c),c:ok?c:null,b,label:r.etapa||r.status,venc:ok&&c<tms(HOJE),deliv:r.delib==='Sim',none:!ok};
}
function renderGantt(){
  const today=tms(HOJE), det=GT_VIEW==='det';
  let base=DMS().filter(r=>(!RD_SIZE||r.size===RD_SIZE)&&(RD_KIND==='all'||(RD_KIND==='p'?r.proj:!r.proj)));
  // filtro de workstream próprio da linha do tempo
  const isOpen=r=>{if(GT_SCOPE!=='open'||!r.proj)return true;const p=PJ.find(x=>x.id===r.proj);return !(p&&/Concluído|Cancelado/.test(p.sit))};
  const wsAll=present(base);if(GT_WS&&!wsAll.includes(GT_WS))GT_WS=null;
  const wsDet=new Set(base.filter(r=>TASKS[r.id]).map(r=>r.ws));
  $('gtWs').innerHTML=`<button class="chip" type="button" data-w="" aria-pressed="${!GT_WS}">Todas</button>`+wsAll.map(w=>{const n=base.filter(r=>r.ws===w&&isOpen(r)&&(!det||TASKS[r.id])).length, off=det&&!wsDet.has(w);return `<button class="chip" type="button" data-w="${w}" aria-pressed="${GT_WS===w}" ${off?'disabled title="Sem etapas detalhadas nesta workstream"':''}><i style="--c:${WC(w)}"></i>${esc(WL(w))} <span class="muted">${n}</span></button>`}).join('');
  if(GT_WS)base=base.filter(r=>r.ws===GT_WS);
  let L=base.map(r=>({r,g:gtRow(r)}));
  if(GT_SCOPE==='open')L=L.filter(x=>!x.g.done);
  const semEt=det?L.filter(x=>!x.g.k).length:0;
  if(det)L=L.filter(x=>x.g.k);
  const rk=g=>g.kind==='d'?(g.venc?0:g.none?2:1):(g.late?3:g.done?5:4);
  L.sort((x,y)=>rk(x.g)-rk(y.g)||(x.g.kind==='d'?(x.g.c||x.g.b||9e15)-(y.g.c||y.g.b||9e15):(y.g.p.desvio-x.g.p.desvio)||(x.g.b||9e15)-(y.g.b||9e15)));
  const nAll=L.length, cap=GT_OPEN?nAll:GT_CAP; const rows=L.slice(0,cap);
  const nVenc=L.filter(x=>x.g.venc).length, nLate=L.filter(x=>x.g.late).length;
  const scopeTxt=GT_WS?` em ${WL(GT_WS)}`:'';
  $('gtH').textContent=!nAll?'Nenhum item com os filtros atuais':det
    ?`${nAll} ${pl(nAll,'demanda','demandas')} com etapas detalhadas${scopeTxt}: ${nVenc} com a etapa atual vencida`
    :`${nAll} ${pl(nAll,'item','itens')} na linha do tempo${scopeTxt}: ${nVenc} ${pl(nVenc,'demanda vencida','demandas vencidas')} e ${nLate} ${pl(nLate,'projeto ativo atrasado','projetos ativos atrasados')}`;
  $('gtP').innerHTML=det
    ?`Cada trecho da barra é uma etapa da demanda, do prazo da etapa anterior até o seu prazo, com o status das tarefas no TeamSpace2 (extração de ${esc(META.etapas_ext||'—')}). O contorno marca a etapa atual; vermelho é prazo vencido com a etapa aberta. A barra azul-marinho é o projeto, da conclusão das tarefas até o término previsto.`
    :`Barra hachurada é a demanda, com a etapa atual escrita: verde no prazo, vermelha vencida. Nas demandas com etapas detalhadas (PTP), ela vai da primeira à última tarefa e o vencimento é o da etapa atual; nas demais, vai da abertura ao início previsto do projeto. Azul-marinho é o projeto, com a duração em meses. Clique numa linha para ver o detalhe.`;
  $('gtL').innerHTML=det
    ?`<span><i class="gt-sw" style="--c:#2E9E5B"></i>Etapa encerrada</span><span><i class="gt-sw gt-ok"></i>Em atendimento ou pendente</span><span><i class="gt-sw gt-late"></i>Aberta com prazo vencido</span><span><i class="gt-sw gt-none"></i>Etapa nova</span><span><i class="gt-sw" style="--c:#36557F"></i>Projeto</span><span>◆ Deliberada</span><span><i class="gt-dash"></i>Hoje (${fdt(HOJE)})</span>`
    :`<span><i class="gt-sw gt-ok"></i>Demanda no prazo</span><span><i class="gt-sw gt-late"></i>Demanda vencida</span><span><i class="gt-sw" style="--c:#36557F"></i>Projeto (meses)</span><span><i class="gt-sw" style="--c:#A9B8CC"></i>Projeto concluído</span><span><i class="gt-sw gt-none"></i>Sem datas de projeto</span><span>◆ Deliberada</span><span><i class="gt-dash"></i>Hoje (${fdt(HOJE)})</span>`;
  const nt=$('gtN');
  if(det&&semEt){nt.hidden=false;nt.textContent=`${semEt} ${pl(semEt,'item','itens')} do filtro não ${semEt===1?'tem':'têm'} etapas detalhadas no TeamSpace2 e ${semEt===1?'aparece':'aparecem'} só na visão macro. Hoje o detalhe de etapas existe para ${META.etapas_n} demandas de PTP.`}else nt.hidden=true;
  const box=$('gantt'); if(!rows.length){box.innerHTML=`<p class="note" style="padding:12px 0">${det?(Object.keys(TASKS).length?'Nenhuma demanda com etapas detalhadas neste filtro. Escolha outra frente ou volte à visão macro.':'Os CSVs atuais não trazem as tarefas das etapas da demanda. Gere o painel com o CSV de tarefas (colunas demanda, etapa, prazo, status) para ver as datas detalhadas.'):'Nenhum item com os filtros atuais.'}</p>`;$('gtMore').hidden=true;return}
  const W=Math.max(box.clientWidth||1200,960), LEFT=280, RIGHT=det?200:150, CW=W-LEFT-RIGHT, RH=det?118:46, BAR=det?15:21, TOP=30, H=TOP+rows.length*RH+10;
  const mn=Math.min(...rows.map(x=>x.g.a||x.g.c||today)), mx=Math.max(...rows.map(x=>x.g.b||x.g.c||today));
  const d0=new Date(det?Math.min(...rows.map(x=>x.g.k?x.g.k.t0:today)):Math.max(Math.min(mn,today),today-400*864e5));const A0=Date.UTC(d0.getFullYear(),d0.getMonth()-1,1);
  const mxDet=det?Math.max(...rows.map(x=>x.g.k?x.g.k.tc:today))+75*864e5:0;
  const d1=new Date(det?Math.max(mxDet,today+120*864e5):Math.min(Math.max(mx,today+200*864e5),Date.UTC(2029,0,1)));const A1=Date.UTC(d1.getFullYear(),d1.getMonth()+1,1);
  const X=t=>LEFT+(Math.min(Math.max(t,A0),A1)-A0)/(A1-A0)*CW;
  const span=(A1-A0)/864e5/30.44, step=span>30?3:span>16?2:1;
  let s=`<svg width="${W}" height="${H}" role="img" aria-label="Linha do tempo de demandas e projetos" font-family="IBM Plex Sans,system-ui,sans-serif"><defs>
   <pattern id="gtG" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="7" height="7" fill="#fff"/><rect width="3" height="7" fill="#8ED3A8"/></pattern>
   <pattern id="gtR" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="7" height="7" fill="#fff"/><rect width="3" height="7" fill="#F3A5A8"/></pattern>
   <pattern id="gtN" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="7" height="7" fill="#fff"/><rect width="3" height="7" fill="#C5CCD5"/></pattern></defs>`;
  for(let dt=new Date(A0);dt.getTime()<=A1;dt.setUTCMonth(dt.getUTCMonth()+1)){const x=X(dt.getTime()),m=dt.getUTCMonth(),lab=m%step===0;
    s+=`<line x1="${x}" x2="${x}" y1="${TOP}" y2="${H-6}" stroke="${lab?'#E6EBE4':'#F3F5F1'}"/>`;
    if(lab)s+=`<text x="${x}" y="${TOP-12}" font-size="11" fill="#56675C" text-anchor="middle">${MNB[m]}/${String(dt.getUTCFullYear()).slice(2)}</text>`}
  const txt=(x,y,t,o)=>`<text x="${x}" y="${y}" font-size="${o.fs||12}" ${o.b?'font-weight="700"':''} fill="${o.c||'#13241B'}" ${o.a?`text-anchor="${o.a}"`:''} ${o.halo?'stroke="#fff" stroke-width="3.5" stroke-linejoin="round" paint-order="stroke"':''} pointer-events="none">${esc(t)}</text>`;
  const dia=(x,cy)=>`<path d="M${x} ${cy-6}L${x+6} ${cy}L${x} ${cy+6}L${x-6} ${cy}Z" fill="#13241B" stroke="#fff" stroke-width="1.4"/>`;
  { const xt0=X(today); s+=`<line x1="${xt0}" x2="${xt0}" y1="${TOP-4}" y2="${H-6}" stroke="#13241B" stroke-width="1.2" stroke-dasharray="4 3" pointer-events="none"/>`; }
  // barra do projeto (comum às duas visões)
  function projBar(g,c,z,yb,cy,showDates){
    let b='',rx=null;
    if(!(c&&z))return {b,rx};
    if(z<c){b+=txt(X(c)+8,cy+4,'▲ término antes do início previsto',{fs:11,c:'#C93A2B'});return {b,rx:X(c)+200}}
    const x1=X(c),x2=X(z),pw=Math.max(x2-x1,2.5),lab=`${mesesBr(c,z)} meses${z>A1?' ▶':''}`,fill=g.done?'#A9B8CC':'#36557F';
    b+=`<rect x="${x1}" y="${yb}" width="${pw}" height="${BAR}" rx="${pw>8?4:1}" fill="${fill}"/>`;if(c<A0&&pw>30)b+=txt(x1+5,cy+4,'◀',{fs:10,c:g.done?'#13241B':'#fff'});
    let after=g.late?` · atrasado${g.p.desvio>0?` +${g.p.desvio} d`:''}`:'';
    if(showDates)after+=` · ${fdt(new Date(c).toISOString().slice(0,10))} → ${fdt(new Date(z).toISOString().slice(0,10))}`;
    const fs=det?11.5:12;
    if(pw>=lab.length*6.8+18){b+=txt(x1+pw/2,cy+4.5,lab,{fs,b:1,c:g.done?'#13241B':'#fff',a:'middle'});rx=x2+10;if(after){b+=txt(rx,cy+4.5,after.slice(3),{fs,b:g.late?1:0,c:g.late?'#C93A2B':'#56675C',halo:1});rx+=after.length*6.4}}
    else{b+=txt(x2+10,cy+4.5,lab+after,{fs,c:'#56675C',halo:1});rx=x2+10+(lab.length+after.length)*6.4}
    return {b,rx};
  }
  rows.forEach(({r,g},i)=>{
    const y0=TOP+i*RH, yb=det?y0+RH-46:y0+(RH-BAR)/2, cy=yb+BAR/2;
    let b='';
    const nm=short(r.pn||r.t,40);
    b+=`<rect class="hl" x="0" y="${y0}" width="${W}" height="${RH}" fill="${det&&i%2?'#FAFBF9':'transparent'}"/><line x1="0" x2="${W}" y1="${y0+RH}" y2="${y0+RH}" stroke="#EEF2EC"/>`;
    b+=`<rect x="8" y="${cy-12}" width="4" height="24" rx="2" fill="${WC(r.ws)}"/>`+txt(20,cy-2,g.p?g.p.id:r.id,{b:1,fs:12.5})+txt(20,cy+13,nm,{fs:11,c:'#56675C'});
    let tipD='', tail=null;
    if(det&&g.k){
      // ---------- visão detalhada: um trecho por etapa ----------
      const k=g.k;let cur=k.t0,curPos=null;const labs=[];
      k.t.forEach((t,j)=>{
        const tp=`<b>${esc(t.e)}</b><br>Prazo ${fdt(new Date(t.t).toISOString().slice(0,10))} · ${esc(t.st)}${t.venc?' <span style="color:#ff9b93">· vencida</span>':''}`;
        const fill=t.st==='Encerrado'?'#2E9E5B':t.st==='Novo'?'url(#gtN)':t.venc?'url(#gtR)':'url(#gtG)';
        const stroke=t.st==='Encerrado'?'#fff':t.st==='Novo'?'#A9B1BC':t.venc?'#D6282F':'#2E9E5B';
        if(j===0){labs.push({x:X(t.t),t,star:false});if(t===k.atual)curPos={a:X(t.t)-4,b:X(t.t)+4};return}
        if(t.t>=cur){const x1=X(cur),x2=X(t.t);
          b+=`<rect x="${x1}" y="${yb}" width="${Math.max(x2-x1,1.5)}" height="${BAR}" fill="${fill}" stroke="${stroke}" stroke-width="1" data-tip="${esc(tp)}"/>`;
          labs.push({x:x2,t,star:false});cur=t.t;if(t===k.atual)curPos={a:x1,b:x2};
        }else{const x=X(t.t);
          b+=`<rect x="${x-1.5}" y="${yb-3}" width="3" height="${BAR+6}" fill="${t.st==='Encerrado'?'#2E9E5B':'#C5CCD5'}" stroke="#C93A2B" stroke-width=".8" data-tip="${esc(tp+'<br>* prazo anterior ao da etapa anterior')}"/>`;
          labs.push({x,t,star:true});if(t===k.atual)curPos={a:x-2,b:x+2}}
      });
      if(k.atual&&curPos){const red=k.atual.venc,c=red?'#C93A2B':'#1B6E35',mx=(curPos.a+curPos.b)/2;
        b+=`<rect x="${curPos.a-1.5}" y="${yb-2.5}" width="${Math.max(curPos.b-curPos.a,2)+3}" height="${BAR+5}" rx="2" fill="none" stroke="${c}" stroke-width="2" pointer-events="none"/><path d="M${mx} ${yb+BAR+3}l-4 6h8z" fill="${c}"/>`;
        b+=`<text x="${Math.max(mx-6,LEFT)}" y="${yb+BAR+21}" font-size="11.5" fill="${c}" stroke="#fff" stroke-width="3" stroke-linejoin="round" paint-order="stroke" pointer-events="none">Etapa atual: <tspan font-weight="700">${esc(k.atual.e)}</tspan> (${esc(k.atual.st.toLowerCase())}${red?' · vencida':''})</text>`}
      if(g.deliv)b+=dia(X(k.t0),cy);
      labs.sort((a,c)=>a.x-c.x);let last=-1e9;labs.forEach(l=>{l.lx=Math.max(l.x,last+14);last=l.lx});
      labs.forEach(l=>{const red=l.t.venc||l.star, col=red?'#C93A2B':'#3E5045';
        b+=`<path d="M${l.x} ${yb-1}L${l.x} ${yb-5}L${l.lx} ${yb-14}" fill="none" stroke="${red?'#EAA29B':'#C2CEC3'}" stroke-width=".8"/>`;
        b+=`<text transform="translate(${l.lx+2},${yb-16}) rotate(-55)" font-size="10.5" fill="${col}" ${red?'font-weight="700"':''} pointer-events="none">${esc((ESHORT[l.t.e]||l.t.e)+(l.star?' *':''))}</text>`});
      b+=projBar(g,k.tc,g.b,yb,cy,true).b;
      tipD=`<b>${esc(short(r.t,70))}</b><br>Etapa atual: <b>${esc(g.label)}</b>${g.venc?' <span style="color:#ff9b93">· vencida</span>':''}<br>Tarefas ${fdt(new Date(k.t0).toISOString().slice(0,10))} → conclusão ${fdt(new Date(k.tc).toISOString().slice(0,10))}${r.fimdem?`<br>Projeto até ${fdt(r.fimdem)}`:''}`;
    }else if(g.kind==='d'&&g.none){
      const a=g.a||g.b, z=g.b||g.a;
      if(a&&z){const x1=X(Math.min(a,z)),x2=X(Math.max(a,z));b+=`<rect x="${x1}" y="${yb}" width="${Math.max(x2-x1,3)}" height="${BAR}" rx="2" fill="url(#gtN)" stroke="#A9B1BC" stroke-width="1.3"/>`+txt(x2+10,cy+4,`${r.etapa||r.status} · sem início previsto`,{fs:11.5,c:'#8A96A3'})}
      tipD=`<b>${esc(short(r.t,70))}</b><br>${esc(r.etapa||r.status)} · sem datas de projeto no SPM${r.fimdem?`<br>Término previsto ${fdt(r.fimdem)}`:''}`;
    }else{
      // ---------- visão macro ----------
      const venc=g.venc, ink=venc?'#B3191F':'#1B6E35';
      if(g.a&&g.c){
        const xa=X(g.a),xc=X(g.c),w=Math.max(xc-xa,3);
        b+=`<rect x="${xa}" y="${yb}" width="${w}" height="${BAR}" rx="4" fill="url(#${venc?'gtR':'gtG'})" stroke="${venc?'#D6282F':'#2E9E5B'}" stroke-width="1.3"/>`;
        if(g.a<A0)b+=txt(xa+4,cy+4,'◀',{fs:11,c:ink});
        if(g.kind==='d'){const fs=[13,11.5].find(f=>g.label.length*f*.62+16<=w);
          const lw=g.label.length*12.5*.6, lx=xa-(g.deliv?13:8);
          if(fs)b+=txt(xa+w/2,cy+4.5,g.label,{fs,b:1,c:ink,a:'middle',halo:1});else if(lx-lw>LEFT+4)b+=txt(lx,cy+4.5,g.label,{fs:12.5,b:1,c:ink,a:'end'});else tail={t:g.label,c:ink}}
        if(g.deliv)b+=dia(xa,cy);
      }
      const pb=projBar(g,g.c,g.b,yb,cy,false);b+=pb.b;
      if(tail){const x=pb.rx||(X(g.c||g.a)+10);b+=txt(x+(pb.rx?6:0),cy+4.5,(pb.rx?'· ':'')+tail.t,{fs:12,b:1,c:tail.c,halo:1})}
      tipD=g.kind==='p'
        ?`<b>${esc(short(g.p.n,70))}</b><br>${esc(g.p.fase)} · ${esc(g.p.sit)}${g.p.desvio>0?` · +${g.p.desvio} dias`:''}<br>${g.a?`Demanda aberta em ${fdt(r.criada)}<br>`:''}Projeto ${fdt(g.p.ini)} → ${fdt(g.p.fim)} (${mesesBr(g.c,g.b)} meses)`
        :g.k
        ?`<b>${esc(short(r.t,70))}</b><br>Etapa atual: <b>${esc(g.label)}</b>${g.k.atual?` (${esc(g.k.atual.st.toLowerCase())}) · prazo ${fdt(new Date(g.k.atual.t).toISOString().slice(0,10))}`:''}${venc?' <span style="color:#ff9b93">· vencido</span>':''}<br>Tarefas ${fdt(new Date(g.k.t0).toISOString().slice(0,10))} → conclusão ${fdt(new Date(g.k.tc).toISOString().slice(0,10))}${r.fimdem?`<br>Projeto até ${fdt(r.fimdem)}`:''}<br>Etapas detalhadas na visão detalhada`
        :`<b>${esc(short(r.t,70))}</b><br>Etapa atual: <b>${esc(g.label)}</b>${venc?' <span style="color:#ff9b93">· início previsto vencido</span>':''}<br>Aberta em ${fdt(r.criada)} → início previsto ${fdt(r.dini)}${r.fimdem?`<br>Projeto até ${fdt(r.fimdem)} (${mesesBr(g.c,g.b)} meses)`:''}${g.deliv?`<br>◆ Deliberada${r.ddelib?' em '+fdt(r.ddelib):''}`:''}`;
    }
    s+=`<g class="gr" data-dm="${esc(r.id)}" tabindex="0" role="button" aria-label="${esc(nm)}" data-tip="${esc(tipD)}">${b}</g>`;
  });
  s+='</svg>';
  box.innerHTML=s;
  const mb=$('gtMore');if(nAll<=GT_CAP)mb.hidden=true;else{mb.hidden=false;mb.textContent=GT_OPEN?'Mostrar menos':`Ver todos os ${nAll} itens`}
}
const gtSeg=(id,key,set)=>$(id).addEventListener('click',e=>{const b=e.target.closest('['+key+']');if(!b)return;set(b.getAttribute(key));$(id).querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',x===b));renderGantt()});
gtSeg('gtView','data-v',v=>{GT_VIEW=v;GT_OPEN=false});
gtSeg('gtScope','data-s',v=>{GT_SCOPE=v});
$('gtWs').addEventListener('click',e=>{const b=e.target.closest('[data-w]');if(!b||b.disabled)return;GT_WS=b.dataset.w||null;GT_OPEN=false;renderGantt()});
$('gtMore').addEventListener('click',()=>{GT_OPEN=!GT_OPEN;renderGantt()});
let gtRz=null;addEventListener('resize',()=>{clearTimeout(gtRz);gtRz=setTimeout(()=>{if(CUR==='road')renderGantt()},150)});""")
rep("""  const mb=$('rdMore');if(L.length<=12)mb.hidden=true;else{mb.hidden=false;mb.textContent=RD_OPEN?'Mostrar menos':`Ver todos os ${L.length} itens`}
}""", """  const mb=$('rdMore');if(L.length<=12)mb.hidden=true;else{mb.hidden=false;mb.textContent=RD_OPEN?'Mostrar menos':`Ver todos os ${L.length} itens`}
  renderGantt();
}""")

# ---------- garantir UTF-8 declarado ----------
assert '<meta charset="utf-8">' in h
open(out_html, 'w', encoding='utf-8', newline='\n').write(h)
print('ok', len(h.encode('utf-8')), 'bytes')
