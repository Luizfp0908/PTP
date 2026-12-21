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
      <p class="prose">Barra hachurada é a demanda, da abertura até o início previsto do projeto, com a etapa atual escrita. Verde: ainda dentro do prazo para virar projeto. Vermelha: o início previsto já passou e o item segue como demanda. Azul-marinho é o projeto, com a duração em meses. Os filtros de frente, porte e tipo acima valem aqui. Clique numa linha para ver o detalhe.</p></div>
    <div class="card box">
      <div style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:center;margin-bottom:12px">
        <div class="legend" id="gtL"></div>
        <div class="seg" id="gtScope" role="group" aria-label="Itens na linha do tempo"><button aria-pressed="true" data-s="open">Em aberto</button><button aria-pressed="false" data-s="all">Inclui concluídos</button></div>
      </div>
      <div class="gt-wrap" id="gantt"></div>
      <button class="more" id="gtMore" type="button" hidden></button>
    </div>
  </div>
  <div class="block" data-ch="Porte por frente">""")
rep("let RD_SIZE=null, RD_KIND='all', RD_OPEN=false;", r"""let RD_SIZE=null, RD_KIND='all', RD_OPEN=false, GT_SCOPE='open', GT_OPEN=false;
/* ===== linha do tempo (estilo Gantt macro) ===== */
const GT_CAP=25;
const tms=d=>d?Date.parse(d+'T12:00:00'):null;
const mesesBr=(a,b)=>nf((b-a)/864e5/30.44,1);
const MNB=['jan','fev','mar','abr','mai','jun','jul','ago','set','out','nov','dez'];
function gtRow(r){
  const p=r.proj?PJ.find(x=>x.id===r.proj):null;
  if(p){
    const a=tms(r.criada), c=tms(p.ini), b=tms(p.fim);
    return {kind:'p',p,a:a&&c&&a<c?a:null,c,b,label:p.fase,venc:false,late:p.sit==='Ativo atrasado',done:/Concluído|Cancelado/.test(p.sit),deliv:r.delib==='Sim'};
  }
  const a=tms(r.criada), c=tms(r.dini), b=tms(r.fimdem);
  const ok=a&&c&&c>=a;
  return {kind:'d',a:ok?a:(a||c),c:ok?c:null,b,label:r.etapa||r.status,venc:ok&&c<tms(HOJE),deliv:r.delib==='Sim',none:!ok};
}
function renderGantt(){
  const today=tms(HOJE);
  let L=DMS().filter(r=>(!RD_SIZE||r.size===RD_SIZE)&&(RD_KIND==='all'||(RD_KIND==='p'?r.proj:!r.proj))).map(r=>({r,g:gtRow(r)}));
  if(GT_SCOPE==='open')L=L.filter(x=>!x.g.done);
  const rk=g=>g.kind==='d'?(g.venc?0:g.none?2:1):(g.late?3:g.done?5:4);
  L.sort((x,y)=>rk(x.g)-rk(y.g)||(x.g.kind==='d'?(x.g.c||x.g.b||9e15)-(y.g.c||y.g.b||9e15):(y.g.p.desvio-x.g.p.desvio)||(x.g.b||9e15)-(y.g.b||9e15)));
  const nAll=L.length, cap=GT_OPEN?nAll:GT_CAP; const rows=L.slice(0,cap);
  const nVenc=L.filter(x=>x.g.venc).length, nLate=L.filter(x=>x.g.late).length;
  $('gtH').textContent=nAll?`${nAll} ${pl(nAll,'item','itens')} na linha do tempo: ${nVenc} ${pl(nVenc,'demanda passou','demandas passaram')} do início previsto e ${nLate} ${pl(nLate,'projeto ativo está atrasado','projetos ativos estão atrasados')}`:'Nenhum item com os filtros atuais';
  $('gtL').innerHTML=`<span><i class="gt-sw gt-ok"></i>Demanda no prazo</span><span><i class="gt-sw gt-late"></i>Demanda com início vencido</span><span><i class="gt-sw" style="--c:#36557F"></i>Projeto (meses)</span><span><i class="gt-sw" style="--c:#A9B8CC"></i>Projeto concluído</span><span><i class="gt-sw gt-none"></i>Sem datas de projeto</span><span>◆ Deliberada</span><span><i class="gt-dash"></i>Hoje (${fdt(HOJE)})</span>`;
  const box=$('gantt'); if(!rows.length){box.innerHTML='<p class="note">Nenhum item com os filtros atuais.</p>';$('gtMore').hidden=true;return}
  const W=Math.max(box.clientWidth||1200,960), LEFT=280, RIGHT=150, CW=W-LEFT-RIGHT, RH=46, BAR=21, TOP=30, H=TOP+rows.length*RH+10;
  const d0=new Date(today);d0.setMonth(d0.getMonth()-12,1);const A0=Date.UTC(d0.getFullYear(),d0.getMonth(),1), A1=Date.UTC(2029,0,1);
  const X=t=>LEFT+(Math.min(Math.max(t,A0),A1)-A0)/(A1-A0)*CW;
  let s=`<svg width="${W}" height="${H}" role="img" aria-label="Linha do tempo de demandas e projetos" font-family="IBM Plex Sans,system-ui,sans-serif"><defs>
   <pattern id="gtG" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="7" height="7" fill="#fff"/><rect width="3" height="7" fill="#8ED3A8"/></pattern>
   <pattern id="gtR" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="7" height="7" fill="#fff"/><rect width="3" height="7" fill="#F3A5A8"/></pattern>
   <pattern id="gtN" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="7" height="7" fill="#fff"/><rect width="3" height="7" fill="#C5CCD5"/></pattern></defs>`;
  for(let dt=new Date(A0);dt.getTime()<=A1;dt.setUTCMonth(dt.getUTCMonth()+1)){const x=X(dt.getTime()),m=dt.getUTCMonth(),lab=m%3===0;
    s+=`<line x1="${x}" x2="${x}" y1="${TOP}" y2="${H-6}" stroke="${lab?'#E6EBE4':'#F1F4EF'}"/>`;
    if(lab)s+=`<text x="${x}" y="${TOP-12}" font-size="11" fill="#56675C" text-anchor="middle">${MNB[m]}/${String(dt.getUTCFullYear()).slice(2)}</text>`}
  const txt=(x,y,t,o)=>`<text x="${x}" y="${y}" font-size="${o.fs||12}" ${o.b?'font-weight="700"':''} fill="${o.c||'#13241B'}" ${o.a?`text-anchor="${o.a}"`:''} ${o.halo?'stroke="#fff" stroke-width="3.5" stroke-linejoin="round" paint-order="stroke"':''} pointer-events="none">${esc(t)}</text>`;
  { const xt0=X(today); s+=`<line x1="${xt0}" x2="${xt0}" y1="${TOP-4}" y2="${H-6}" stroke="#13241B" stroke-width="1.2" stroke-dasharray="4 3" pointer-events="none"/>`; }
  rows.forEach(({r,g},i)=>{
    const y0=TOP+i*RH, yb=y0+(RH-BAR)/2, cy=yb+BAR/2;
    let b='';
    const nm=short(r.pn||r.t,40);
    b+=`<rect class="hl" x="0" y="${y0}" width="${W}" height="${RH}" fill="transparent"/><line x1="0" x2="${W}" y1="${y0+RH}" y2="${y0+RH}" stroke="#EEF2EC"/>`;
    b+=`<rect x="8" y="${cy-12}" width="4" height="24" rx="2" fill="${WC(r.ws)}"/>`+txt(20,cy-2,g.p?g.p.id:r.id,{b:1,fs:12.5})+txt(20,cy+13,nm,{fs:11,c:'#56675C'});
    let tipD='', tail=null, rx=null;
    if(g.kind==='d'&&g.none){
      const a=g.a||g.b, z=g.b||g.a;
      if(a&&z){const x1=X(Math.min(a,z)),x2=X(Math.max(a,z));b+=`<rect x="${x1}" y="${yb}" width="${Math.max(x2-x1,3)}" height="${BAR}" rx="2" fill="url(#gtN)" stroke="#A9B1BC" stroke-width="1.3"/>`+txt(x2+10,cy+4,`${r.etapa||r.status} · sem início previsto`,{fs:11.5,c:'#8A96A3'})}
      tipD=`<b>${esc(short(r.t,70))}</b><br>${esc(r.etapa||r.status)} · sem datas de projeto no SPM${r.fimdem?`<br>Término previsto ${fdt(r.fimdem)}`:''}`;
    }else{
      const venc=g.venc, ink=venc?'#B3191F':'#1B6E35';
      if(g.a&&g.c){
        const xa=X(g.a),xc=X(g.c),w=Math.max(xc-xa,3);
        b+=`<rect x="${xa}" y="${yb}" width="${w}" height="${BAR}" rx="4" fill="url(#${venc?'gtR':'gtG'})" stroke="${venc?'#D6282F':'#2E9E5B'}" stroke-width="1.3"/>`;
        if(g.a<A0)b+=txt(xa+4,cy+4,'◀',{fs:11,c:ink});
        if(g.kind==='d'){const fs=[13,11.5].find(f=>g.label.length*f*.62+16<=w);
          const lw=g.label.length*12.5*.6, lx=xa-(g.deliv?13:8);
          if(fs)b+=txt(xa+w/2,cy+4.5,g.label,{fs,b:1,c:ink,a:'middle',halo:1});else if(lx-lw>LEFT+4)b+=txt(lx,cy+4.5,g.label,{fs:12.5,b:1,c:ink,a:'end'});else tail={t:g.label,c:ink}}
        if(g.deliv)b+=`<path d="M${xa} ${cy-6}L${xa+6} ${cy}L${xa} ${cy+6}L${xa-6} ${cy}Z" fill="#13241B" stroke="#fff" stroke-width="1.4"/>`;
      }
      const c=g.c, z=g.b;
      if(c&&z&&z>=c){
        const x1=X(c),x2=X(z),pw=Math.max(x2-x1,2.5),lab=`${mesesBr(c,z)} meses${z>A1?' ▶':''}`,fill=g.done?'#A9B8CC':'#36557F';
        b+=`<rect x="${x1}" y="${yb}" width="${pw}" height="${BAR}" rx="${pw>8?4:1}" fill="${fill}"/>`;if(c<A0&&pw>30)b+=txt(x1+5,cy+4,'◀',{fs:10,c:g.done?'#13241B':'#fff'});
        let after='';
        if(g.late)after=` · atrasado${g.p.desvio>0?` +${g.p.desvio} d`:''}`;
        if(pw>=lab.length*6.8+18){b+=txt(x1+pw/2,cy+4.5,lab,{fs:12,b:1,c:g.done?'#13241B':'#fff',a:'middle'});rx=x2+10;if(after){b+=txt(rx,cy+4.5,after.slice(3),{fs:12,b:1,c:'#C93A2B',halo:1});rx+=after.length*6.6}}
        else{b+=txt(x2+10,cy+4.5,lab,{fs:12,c:'#8A96A3'})+(after?txt(x2+10+lab.length*6.6,cy+4.5,after,{fs:12,b:1,c:'#C93A2B',halo:1}):'');rx=x2+10+(lab.length+after.length)*6.6}
        if(tail)b+=txt(rx+(rx>x2+10?6:0),cy+4.5,(rx>x2+10?'· ':'')+tail.t,{fs:12,b:1,c:tail.c,halo:1});
      }else if(c&&z&&z<c)b+=txt(X(c)+8,cy+4,'▲ término antes do início previsto',{fs:11,c:'#C93A2B'});
      tipD=g.kind==='p'
        ?`<b>${esc(short(g.p.n,70))}</b><br>${esc(g.p.fase)} · ${esc(g.p.sit)}${g.p.desvio>0?` · +${g.p.desvio} dias`:''}<br>${g.a?`Demanda aberta em ${fdt(r.criada)}<br>`:''}Projeto ${fdt(g.p.ini)} → ${fdt(g.p.fim)} (${mesesBr(g.c,g.b)} meses)`
        :`<b>${esc(short(r.t,70))}</b><br>Etapa atual: <b>${esc(g.label)}</b>${venc?' <span style="color:#ff9b93">· início previsto vencido</span>':''}<br>Aberta em ${fdt(r.criada)} → início previsto ${fdt(r.dini)}${r.fimdem?`<br>Projeto até ${fdt(r.fimdem)} (${mesesBr(g.c,g.b)} meses)`:''}${g.deliv?`<br>◆ Deliberada${r.ddelib?' em '+fdt(r.ddelib):''}`:''}`;
    }
    s+=`<g class="gr" data-dm="${esc(r.id)}" tabindex="0" role="button" aria-label="${esc(nm)}" data-tip="${esc(tipD)}">${b}</g>`;
  });
  s+='</svg>';
  box.innerHTML=s;
  const mb=$('gtMore');if(nAll<=GT_CAP)mb.hidden=true;else{mb.hidden=false;mb.textContent=GT_OPEN?'Mostrar menos':`Ver todos os ${nAll} itens`}
}
$('gtScope').addEventListener('click',e=>{const b=e.target.closest('[data-s]');if(!b)return;GT_SCOPE=b.dataset.s;$('gtScope').querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',x===b));renderGantt()});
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
