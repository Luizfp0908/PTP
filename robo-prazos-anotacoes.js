/*
 * ROBÔ DE PRAZOS DAS TAREFAS DA DEMANDA (ServiceNow SPM)
 * ------------------------------------------------------
 * Uso rápido (lista de demandas):
 *   PTP.lista()       -> abre uma caixa: cole os DMN (do Excel, um por linha) -> mostra a simulação
 *   PTP.executar()    -> grava essas mesmas demandas
 *   ou direto: PTP.simularLista('DMN0001853, DMN0005426')  /  PTP.executarLista('...')
 *
 * Como usar:
 *   1. Abra o ServiceNow logado (de preferência uma lista clássica, ex.: .../dmn_demand_list.do).
 *   2. F12 > Console > cole este arquivo inteiro > Enter.
 *   3. PTP.inspecionar('DMN0005426')  -> mostra os nomes técnicos dos campos (ajuste o CONFIG se precisar).
 *   4. PTP.simular()                  -> mostra no console o que SERIA feito (não grava nada).
 *   5. PTP.executar()                 -> grava os prazos nas tarefas.
 *
 * Regra: lê o "Tech Review" e a etapa atual ("Status") da demanda e calcula o "Prazo" de TODAS
 * as etapas (as já passadas ficam com datas no passado). Cria a tarefa da etapa se ela não existir.
 * Âncora padrão ('criacao'): a Entrada começa na data de criação da demanda e tudo é somado
 *   para frente (mostra o atraso real; etapa onde deveria estar = Pendente).
 * Âncora 'etapaAtualHoje': a etapa atual começa na data base (hoje).
 *   - etapas seguintes: soma os dias para frente;
 *   - etapas anteriores: volta para trás (a anterior termina hoje, a de antes termina hoje - dias da anterior...).
 * Status das tarefas: etapas passadas = Encerrado, etapa atual = Em atendimento,
 *   etapas à frente da atual com prazo vencido + a etapa onde deveria estar = Pendente, demais = Novo.
 * Ex.: Padrão em "Classificação" (Entrada 30, Arquitetura 14, Classificação 30), hoje = 18/12:
 *      Entrada = 04/12, Arquitetura = 18/12, Classificação = 17/01, Comitê = 24/01 ...
 */
(function () {
  const CONFIG = {
    tabelaDemanda: 'tsp2_demand',   // "Demanda do TeamSpace2" (tabela filha de dmn_demand, onde ficam os campos próprios)
    tabelaTarefa: 'tsp2_demand_task', // confirmado pelo botão Novo(a) da aba Tarefas da demanda

    // Quais demandas processar (encoded query). Exemplos:
    //   'numberINDMN0001853,DMN0005426'
    //   'active=true^portfolio.nameLIKEIndustrial'
    filtroDemandas: 'number=DMN0005426', // troque para 'active=true' para rodar em todas

    // Nomes técnicos dos campos (confira com PTP.inspecionar)
    campoTechReview: 'u_tech_review', // coluna "Tech Review"
    campoWorkstream: 'u_principal_workstream', // "Workstream Principal"
    campoEtapa: 'state',              // coluna "Status" (confirmado: state = 'Entrada')
    campoTarefaDemanda: 'parent',     // na tarefa, o campo "Primário" que aponta para a demanda
    campoTarefaNome: 'short_description', // "Descrição resumida"
    campoTarefaPrazo: 'due_date',     // "Prazo"
    campoTarefaStatus: 'state',       // "Status" da tarefa

    // Status de cada tarefa (texto igual ao da lista "Status" do formulário da tarefa)
    atualizarStatus: true,
    renomearTarefas: true,     // tarefa reconhecida com outro nome (ex.: "Entrada") é renomeada para o padrão (01_Entrada)
    projetoConcluido: true,    // demanda que já virou projeto: todas as tarefas Encerrado (datas desde a criação)
    lerOpcoesStatus: false,    // false = usa os códigos padrão (Novo=1, Em atendimento=2, Encerrado=3, Pendente=-5)
                               // (seu usuário não pode ler a lista de opções: dava erro 403 no console)     // também acerta o Status das tarefas que já existem
    status: {
      passada: 'Encerrado',        // etapas que já passaram
      atual: 'Em atendimento',     // etapa em que a demanda está
      pendente: 'Pendente',        // etapas atrasadas: prazo já venceu e não foram feitas + onde deveria estar
      futura: 'Novo',              // as demais
    },

    dataBase: 'hoje',          // 'hoje' ou 'AAAA-MM-DD'
    // 'etapaAtualHoje' = etapa atual começa na dataBase; anteriores calculadas para trás.
    // 'criacao'        = Entrada começa na data de criação da demanda e tudo é somado para frente.
    // 'historico' = usa as datas reais em que a demanda mudou de Status (Atividades/Mudanças do campo):
    //   etapas passadas terminam na data em que a demanda saiu delas; a etapa atual começa na data
    //   em que entrou nela, e os prazos seguintes são somados a partir daí.
    //   Se não conseguir ler o histórico de uma demanda, usa 'criacao' para ela.
    ancora: 'historico',
    // true = a etapa atual vence em HOJE + dias da tabela (ex.: Fast Track em Entrada = hoje + 14)
    //        e as próximas somam os dias da tabela a partir daí; as passadas seguem o histórico
    etapaAtualAPartirDeHoje: false,
    // valor interno do Status da demanda -> etapa (usado ao ler o histórico; completado sozinho com o que o robô vê)
    // Para demanda sem histórico: data em que entrou na etapa atual, ex.: { 'DMN0004282': '2026-10-15' }
    inicioEtapaAtual: {},
    // Histórico à mão quando o robô não consegue ler as Atividades: { 'DMN...': { 'Etapa': 'AAAA-MM-DD', ... } }
    historicoManual: {},
    mapaEstadoDemanda: { '10': 'Entrada', '20': 'Detalhamento de arquitetura', '30': 'Classificação', '40': 'Comitê de arquitetura', '-4': 'Validação financeira' },
    diasUteis: false,          // true = pula sábado e domingo
    sobrescreverPrazo: true,   // true = recalcula o Prazo mesmo se já estiver preenchido (false = só preenche vazios)
    criarTarefasFaltantes: true,  // true = cria a tarefa da etapa se ela não existir
    horaPrazo: '17:00',        // hora do Prazo, no horário local (Brasília)
  };

  // Ordem das etapas e dias por Tech Review (tabela da planilha)
  const ETAPAS = ['Entrada', 'Arquitetura', 'Classificação', 'Comitê de arquitetura',
    'Validação financeira', 'Governança de TI', 'Aprovação', 'Gov. Financeira', 'Concluído'];

  // Nome com que cada tarefa é criada (mesma ordem de ETAPAS)
  const NOMES_TAREFA = ['01_Entrada', '02_Detalhamento arquitetura', '03_Classificação',
    '04_Comitê de Arquitetura', '05_Validação Financeira', '06_Governança de TI',
    '07_Aprovação', '08_Gov Financeira', '09_Concluído'];

  const DIAS = {
    'fast track':   [14, 7, 7, 7, 3, 7, 7, 14, 3],
    'estudo':       [60, 14, 7, 7, 3, 30, 7, 45, 3],
    'padrao':       [30, 14, 30, 7, 3, 7, 7, 14, 3],
    'simplificado': [14, 7, 7, 7, 3, 7, 7, 14, 3],
  };

  // Outros nomes que podem aparecer no Status / nome da tarefa -> etapa oficial
  const APELIDOS = {
    'detalhamento de arquitetura': 'Arquitetura',
    'detalhamento arquitetura': 'Arquitetura',
    'conclusao': 'Concluído',
    'concluida': 'Concluído',
    'comite de arquitetura': 'Comitê de arquitetura',
    'governanca financeira': 'Gov. Financeira',
    'gov financeira': 'Gov. Financeira',
    'governanca ti': 'Governança de TI',
  };

  // ---------------- utilitários ----------------
  const norm = (s) => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .toLowerCase().replace(/[.\-_]/g, ' ').replace(/\s+/g, ' ').trim();

  const ETAPAS_N = ETAPAS.map(norm);

  function indiceEtapa(texto) {
    // nomes no padrão "01_Entrada", "02_Detalhamento arquitetura"...: usa o número
    const m = String(texto || '').trim().match(/^0?([1-9])\s*_/);
    if (m) return Number(m[1]) - 1;
    const t = norm(texto);
    if (!t) return -1;
    const apelido = Object.keys(APELIDOS).find((a) => t.includes(a));
    if (apelido) return ETAPAS_N.indexOf(norm(APELIDOS[apelido]));
    let i = ETAPAS_N.indexOf(t);
    if (i >= 0) return i;
    // procura a etapa mais longa contida no texto (ex.: "PTP - Validação Financeira")
    let melhor = -1;
    ETAPAS_N.forEach((e, k) => { if (t.includes(e) && (melhor < 0 || e.length > ETAPAS_N[melhor].length)) melhor = k; });
    return melhor;
  }

  function token() {
    const ck = window.g_ck || (window.top && window.top.g_ck) || (window.NOW && window.NOW.g_ck);
    if (!ck) throw new Error('Token g_ck não encontrado. Abra uma página clássica (ex.: /dmn_demand_list.do) e rode de novo.');
    return ck;
  }

  async function api(metodo, caminho, corpo) {
    const r = await fetch('/api/now/table/' + caminho, {
      method: metodo,
      headers: { 'Accept': 'application/json', 'Content-Type': 'application/json', 'X-UserToken': token() },
      body: corpo ? JSON.stringify(corpo) : undefined,
    });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(`${metodo} ${caminho} -> ${r.status} ${JSON.stringify(j.error || j)}`);
    return j.result;
  }

  const qs = (o) => Object.entries(o).map(([k, v]) => k + '=' + encodeURIComponent(v)).join('&');
  const disp = (campo) => (campo && typeof campo === 'object') ? (campo.display_value || campo.value || '') : (campo || '');
  const val = (campo) => (campo && typeof campo === 'object') ? (campo.value || '') : (campo || '');

  function hoje() {
    if (CONFIG.dataBase !== 'hoje') return new Date(CONFIG.dataBase + 'T12:00:00');
    const d = new Date(); d.setHours(12, 0, 0, 0); return d;
  }

  function somarDias(data, n) { // n negativo = volta no tempo
    const d = new Date(data);
    if (!CONFIG.diasUteis) { d.setDate(d.getDate() + n); return d; }
    const passo = n < 0 ? -1 : 1;
    let falta = Math.abs(n);
    while (falta > 0) { d.setDate(d.getDate() + passo); if (d.getDay() !== 0 && d.getDay() !== 6) falta--; }
    return d;
  }

  // Prazo (data final) de cada etapa
  // Datas reais: transicoes = [{ idx, data }] em ordem (idx = etapa para onde a demanda foi)
  function prazosPeloHistorico(dias, iAtual, dataCriacao, transicoes) {
    const criacao = new Date(String(dataCriacao).slice(0, 10) + 'T12:00:00');
    const linha = [{ idx: 0, data: criacao }, ...transicoes];
    // início da etapa atual = última vez que entrou nela
    const entradas = linha.filter((t) => t.idx === iAtual);
    if (!entradas.length) return null;
    const inicioAtual = entradas[entradas.length - 1].data;
    const prazos = new Array(ETAPAS.length);
    for (let k = 0; k < iAtual; k++) {
      // fim da etapa k = última vez que a demanda passou de uma etapa <= k para uma etapa > k (até o início da atual)
      let fim = null;
      for (let j = 1; j < linha.length; j++) {
        if (linha[j].data > inicioAtual) break;
        if (linha[j - 1].idx <= k && linha[j].idx > k) fim = linha[j].data;
      }
      prazos[k] = fim || inicioAtual;
    }
    let d = inicioAtual;
    for (let k = iAtual; k < ETAPAS.length; k++) { d = somarDias(d, dias[k]); prazos[k] = d; }
    if (iAtual === ETAPAS.length - 1) prazos[iAtual] = inicioAtual; // concluída: termina quando entrou em Concluído
    return prazos;
  }

  // Lê as mudanças do Status da demanda (o que aparece em Atividades). Tenta sys_audit e depois sys_history_line.
  const semAcesso = {};
  // o histórico costuma vir duplicado (mesmo valor, mesmo dia): fica só a primeira de cada sequência igual
  const semRepetidas = (l) => l.filter((t, i) => i === 0 || t.valor !== l[i - 1].valor);

  async function lerTransicoes(demandaId) {
    const t = await lerTransicoesBrutas(demandaId);
    return t ? semRepetidas(t) : t;
  }

  const diagnostico = {}; // demandaId -> o que cada fonte respondeu (para PTP.historico)
  const paraData = (s) => { const x = new Date(String(s).replace(' ', 'T') + 'Z'); x.setHours(12, 0, 0, 0); return x; };

  async function lerTransicoesBrutas(demandaId) {
    const diag = diagnostico[demandaId] = [];
    const consultas = [
      // sys_audit: com o nome da tabela (usa o índice tablename+documentkey; sem ele a consulta pode estourar o tempo)
      ['sys_audit', `tablenameIN${CONFIG.tabelaDemanda},dmn_demand^documentkey=${demandaId}^fieldname=${CONFIG.campoEtapa}^ORDERBYsys_created_on`, 'newvalue,sys_created_on'],
      ['sys_audit', `documentkey=${demandaId}^fieldname=${CONFIG.campoEtapa}^ORDERBYsys_created_on`, 'newvalue,sys_created_on'],
      // sys_history_line: é o que alimenta a tela de Atividades
      ['sys_history_line', `set.id=${demandaId}^field=${CONFIG.campoEtapa}^ORDERBYupdate_time`, 'new,new_value,update_time'],
    ];
    for (const [tabela, query, campos] of consultas) {
      if (semAcesso[tabela]) { diag.push({ fonte: tabela, resultado: 'sem permissão (403)' }); continue; }
      try {
        const lista = await api('GET', `${tabela}?${qs({ sysparm_query: query, sysparm_fields: campos, sysparm_limit: 500 })}`);
        diag.push({ fonte: tabela, resultado: `${lista.length} registro(s)` });
        if (!lista.length) continue;
        if (tabela === 'sys_audit') {
          return lista.map((a) => ({ idx: indiceEtapa(CONFIG.mapaEstadoDemanda[a.newvalue] || a.newvalue), valor: a.newvalue, data: paraData(a.sys_created_on) }));
        }
        return lista.map((a) => ({ idx: indiceEtapa(a.new || CONFIG.mapaEstadoDemanda[a.new_value]), valor: a.new_value, data: paraData(a.update_time) }));
      } catch (e) {
        if (/ 403 /.test(e.message)) semAcesso[tabela] = true;
        diag.push({ fonte: tabela, resultado: 'erro ' + e.message.split('->').pop().trim().slice(0, 200) });
      }
    }
    return null;
  }

  // Histórico informado à mão (copiado da tela de Atividades), ex.:
  //   PTP.CONFIG.historicoManual['DMN0004282'] = { 'Validação financeira': '2026-11-03', 'Governança de TI': '2026-11-04' }
  function transicoesManuais(numero) {
    const h = CONFIG.historicoManual[numero];
    if (!h) return null;
    return Object.entries(h).map(([etapa, data]) => ({ idx: indiceEtapa(etapa), valor: etapa, data: new Date(data + 'T12:00:00') }))
      .filter((t) => t.idx >= 0).sort((a, b) => a.data - b.data);
  }

  function calcularPrazos(dias, iAtual, dataCriacao) {
    const prazos = new Array(ETAPAS.length);
    if (CONFIG.ancora === 'criacao' || CONFIG.ancora === 'historico') {
      const ini = new Date(String(dataCriacao).slice(0, 10) + 'T12:00:00');
      let d = isNaN(ini) ? hoje() : ini;
      for (let k = 0; k < ETAPAS.length; k++) { d = somarDias(d, dias[k]); prazos[k] = d; }
      return prazos;
    }
    const inicioAtual = hoje();
    let d = inicioAtual;
    for (let k = iAtual; k < ETAPAS.length; k++) { d = somarDias(d, dias[k]); prazos[k] = d; }
    d = inicioAtual; // etapa anterior termina quando a atual começa
    for (let k = iAtual - 1; k >= 0; k--) { prazos[k] = d; d = somarDias(d, -dias[k]); }
    return prazos;
  }

  const ymd = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  // O ServiceNow guarda data/hora em UTC: converte "dia X às 17:00 de Brasília" para UTC
  function prazoUTC(data) {
    const [h, m] = CONFIG.horaPrazo.split(':').map(Number);
    const d = new Date(data); d.setHours(h, m || 0, 0, 0);
    return d.toISOString().slice(0, 19).replace('T', ' ');
  }
  const br = (d) => ymd(d).split('-').reverse().join('/');

  // Converte o texto do Status (ex.: 'Em atendimento') no valor interno (ex.: '2')
  let opcoesStatus = null;
  async function carregarOpcoesStatus() {
    if (opcoesStatus) return opcoesStatus;
    let lista = [];
    if (CONFIG.lerOpcoesStatus) for (const tabela of [CONFIG.tabelaTarefa, 'dmn_demand_task', 'planned_task', 'task']) {
      try {
        lista = await api('GET', `sys_choice?${qs({ sysparm_query: `name=${tabela}^element=${CONFIG.campoTarefaStatus}^inactive=false`, sysparm_fields: 'label,value,language', sysparm_limit: 200 })}`);
      } catch (e) { lista = []; }
      if (lista.length) break;
    }
    // valores padrão do ServiceNow, caso a lista de opções não possa ser lida
    const padrao = [{ label: 'Novo', value: '1' }, { label: 'Em atendimento', value: '2' },
      { label: 'Encerrado', value: '3' }, { label: 'Pendente', value: '-5' }];
    const idioma = (lista.find((c) => c.language === 'pt') ? 'pt' : null);
    opcoesStatus = lista.length ? lista.filter((c) => !idioma || c.language === idioma) : padrao;
    return opcoesStatus;
  }

  async function valorStatus(texto) {
    const t = norm(texto);
    const ops = await carregarOpcoesStatus();
    const achou = ops.find((c) => norm(c.label) === t) || ops.find((c) => norm(c.label).startsWith(t))
      || ops.find((c) => norm(c.label).includes(t)) || ops.find((c) => norm(c.value) === t);
    if (!achou) throw new Error(`Status "${texto}" não existe. Opções: ${ops.map((c) => c.label).join(', ')}`);
    return achou.value;
  }

  // ---------------- lógica ----------------
  let grupos = []; // workstreams escolhidos (ex.: ['ptp', 'atr', 'infra']); vazio = sem filtro de workstream

  async function montarPlano() {
    const demandas = (await api('GET', CONFIG.tabelaDemanda + '?' + qs({
      sysparm_query: CONFIG.filtroDemandas,
      sysparm_display_value: 'all',
      sysparm_fields: ['sys_id', 'number', 'short_description', 'sys_created_on', 'stage', 'project', CONFIG.campoWorkstream, CONFIG.campoTechReview, CONFIG.campoEtapa].join(','),
      sysparm_limit: 2000,
    }))).filter((d) => !grupos.length || grupos.some((g) => norm(disp(d[CONFIG.campoWorkstream])).includes(g) || norm(val(d[CONFIG.campoWorkstream])).includes(g)));

    const acoes = [];
    const avisos = [];
    // quando a lista foi informada, avisa os números que não foram encontrados
    const pedidos = (CONFIG.filtroDemandas.match(/^numberIN(.*)$/) || [])[1];
    if (pedidos) {
      const achados = new Set(demandas.map((d) => disp(d.number).toUpperCase()));
      pedidos.split(',').filter((n) => !achados.has(n)).forEach((n) => avisos.push({ demanda: n, motivo: 'Demanda não encontrada (número errado ou não é do TeamSpace2)' }));
    }
    const valores = {};
    for (const [fase, texto] of Object.entries(CONFIG.status)) valores[fase] = await valorStatus(texto);
    const dataHoje = hoje();

    // aprende valor -> texto do Status com as próprias demandas lidas
    demandas.forEach((d) => { const v = val(d[CONFIG.campoEtapa]); if (v && disp(d[CONFIG.campoEtapa]) && !CONFIG.mapaEstadoDemanda[v]) CONFIG.mapaEstadoDemanda[v] = disp(d[CONFIG.campoEtapa]); });

    for (const d of demandas) {
      const num = disp(d.number);
      const tipo = norm(disp(d[CONFIG.campoTechReview]));
      const etapaTxt = disp(d[CONFIG.campoEtapa]);
      const dias = DIAS[tipo];
      // demanda que já virou projeto = todas as etapas concluídas
      const virouProjeto = CONFIG.projetoConcluido && (norm(etapaTxt).includes('projeto')
        || norm(val(d.stage)) === 'project' || !!val(d.project));
      const iAtual = virouProjeto ? ETAPAS.length - 1 : indiceEtapa(etapaTxt);

      if (!dias) { avisos.push({ demanda: num, motivo: `Tech Review desconhecido: "${disp(d[CONFIG.campoTechReview])}"` }); continue; }
      if (iAtual < 0) { avisos.push({ demanda: num, motivo: `Etapa não mapeada: "${etapaTxt}"` }); continue; }

      const tarefasBrutas = await api('GET', CONFIG.tabelaTarefa + '?' + qs({
        sysparm_query: `${CONFIG.campoTarefaDemanda}=${val(d.sys_id)}`,
        sysparm_display_value: 'all',
        sysparm_fields: ['sys_id', 'number', CONFIG.campoTarefaDemanda, CONFIG.campoTarefaNome, CONFIG.campoTarefaPrazo, CONFIG.campoTarefaStatus].join(','),
        sysparm_limit: 200,
      }));
      // segurança: se o nome do campo de vínculo estiver errado o ServiceNow pode ignorar o filtro
      // e devolver tarefas de outras demandas; só aceita as que apontam mesmo para esta demanda
      const tarefas = tarefasBrutas.filter((t) => val(t[CONFIG.campoTarefaDemanda]) === val(d.sys_id));
      if (tarefasBrutas.length !== tarefas.length) {
        throw new Error(`O campo "${CONFIG.campoTarefaDemanda}" não parece ligar a tarefa à demanda (vieram tarefas de outras demandas). Corrija CONFIG.campoTarefaDemanda antes de continuar.`);
      }

      if (!tarefas.length && !CONFIG.criarTarefasFaltantes) {
        avisos.push({ demanda: num, motivo: 'Sem tarefas da demanda (nada a preencher)' });
        continue;
      }

      let prazos = null;
      let base = CONFIG.ancora;
      const manual = CONFIG.inicioEtapaAtual[num];
      if (manual) {
        // data informada à mão para o início da etapa atual (demanda sem histórico)
        prazos = prazosPeloHistorico(dias, iAtual, val(d.sys_created_on), [{ idx: iAtual, data: new Date(manual + 'T12:00:00') }]);
        // etapas anteriores: contadas para trás a partir dessa data (a anterior termina nela)
        let volta = new Date(manual + 'T12:00:00');
        for (let k = iAtual - 1; k >= 0; k--) { prazos[k] = volta; volta = somarDias(volta, -dias[k]); }
        base = 'data manual';
      } else if (CONFIG.ancora === 'historico') {
        const manuais = transicoesManuais(num);
        const transicoes = manuais || await lerTransicoes(val(d.sys_id));
        // Status fora das etapas (ex.: 100, 110, 120) são ignorados; vale a data mais recente de cada etapa
        if (transicoes) prazos = prazosPeloHistorico(dias, iAtual, val(d.sys_created_on), transicoes.filter((t) => t.idx >= 0));
        else if (iAtual === 0) prazos = prazosPeloHistorico(dias, 0, val(d.sys_created_on), []); // nunca mudou: começou na criação
        base = prazos ? (manuais ? 'histórico manual' : 'histórico') : 'criação (sem histórico)';
        // etapas antes da primeira data conhecida (histórico incompleto): estimadas para trás pela tabelinha
        if (prazos && transicoes && transicoes.length) {
          const primeira = transicoes.filter((t) => t.idx >= 0)[0];
          if (primeira && manuais) {
            let volta = primeira.data;
            for (let k = primeira.idx - 1; k >= 0; k--) { prazos[k] = volta; volta = somarDias(volta, -dias[k]); }
          }
        }
      }
      if (!prazos) prazos = calcularPrazos(dias, iAtual, val(d.sys_created_on));
      if (CONFIG.etapaAtualAPartirDeHoje && !virouProjeto && iAtual < ETAPAS.length - 1) {
        prazos[iAtual] = somarDias(dataHoje, dias[iAtual]);
        for (let k = iAtual + 1; k < ETAPAS.length; k++) prazos[k] = somarDias(prazos[k - 1], dias[k]);
        for (let k = 0; k < iAtual; k++) if (prazos[k] > dataHoje) prazos[k] = dataHoje; // etapa passada não termina depois de hoje
      }
      // etapa em que a demanda deveria estar hoje, pelas datas (a primeira cujo prazo ainda não venceu)
      let iDeveria = prazos.findIndex((p) => ymd(p) >= ymd(dataHoje));
      if (iDeveria < 0) iDeveria = ETAPAS.length - 1;
      // tarefas que já existem mas cujo nome não corresponde a nenhuma etapa
      const naoReconhecidas = tarefas.filter((t) => indiceEtapa(disp(t[CONFIG.campoTarefaNome])) < 0);
      if (naoReconhecidas.length) {
        avisos.push({ demanda: num, motivo: `Tem ${naoReconhecidas.length} tarefa(s) com nome não reconhecido (o robô cria as etapas ao lado delas): `
          + naoReconhecidas.map((t) => `"${disp(t[CONFIG.campoTarefaNome])}"`).join(', ') });
      }

      for (let k = 0; k < ETAPAS.length; k++) {
        const data = prazos[k];
        const tarefa = tarefas.find((t) => indiceEtapa(disp(t[CONFIG.campoTarefaNome])) === k);
        const prazoAtual = tarefa ? val(tarefa[CONFIG.campoTarefaPrazo]) : '';

        let fase;
        if (k < iAtual) fase = 'passada';
        else if (k === iAtual) fase = (k === ETAPAS.length - 1) ? 'passada' : 'atual'; // demanda concluída: tudo encerrado
        else if (k <= iDeveria) fase = 'pendente'; // prazo já passou e não foi feita, ou é onde deveria estar
        else fase = 'futura';

        const mudar = {};
        if (tarefa && CONFIG.renomearTarefas && disp(tarefa[CONFIG.campoTarefaNome]).trim() !== NOMES_TAREFA[k]) {
          mudar[CONFIG.campoTarefaNome] = NOMES_TAREFA[k];
        }
        const prazoGravar = prazoUTC(data);
        if ((!tarefa || !prazoAtual || CONFIG.sobrescreverPrazo) && prazoAtual !== prazoGravar) mudar[CONFIG.campoTarefaPrazo] = prazoGravar;
        if (!tarefa || (CONFIG.atualizarStatus && val(tarefa[CONFIG.campoTarefaStatus]) !== valores[fase])) {
          mudar[CONFIG.campoTarefaStatus] = valores[fase];
        }

        let acao;
        if (tarefa) acao = Object.keys(mudar).length ? 'atualizar' : 'manter';
        else acao = CONFIG.criarTarefasFaltantes ? 'criar' : 'sem tarefa';

        acoes.push({
          demanda: num, techReview: disp(d[CONFIG.campoTechReview]), etapaAtual: virouProjeto ? `${etapaTxt} (virou projeto)` : etapaTxt,
          etapa: ETAPAS[k], nomeTarefa: NOMES_TAREFA[k], fase,
          dias: dias[k], base, prazoNovo: br(data), statusNovo: CONFIG.status[fase],
          tarefa: tarefa ? disp(tarefa.number) : '-', nomeAtual: tarefa ? disp(tarefa[CONFIG.campoTarefaNome]) : '', prazoAtual: tarefa ? disp(tarefa[CONFIG.campoTarefaPrazo]) : '',
          statusAtual: tarefa ? disp(tarefa[CONFIG.campoTarefaStatus]) : '',
          acao, _demandaId: val(d.sys_id), _tarefaId: tarefa ? val(tarefa.sys_id) : null, _mudar: mudar,
        });
      }
    }
    return { acoes, avisos };
  }

  function mostrar({ acoes, avisos }) {
    console.table(acoes.map(({ _demandaId, _tarefaId, _mudar, ...r }) => r));
    if (avisos.length) {
      const porMotivo = {};
      avisos.forEach((a) => { porMotivo[a.motivo] = (porMotivo[a.motivo] || 0) + 1; });
      console.warn(`${avisos.length} aviso(s) (demandas ignoradas ou com tarefas de nome diferente). Resumo:`);
      console.table(Object.entries(porMotivo).map(([motivo, demandas]) => ({ motivo, demandas })).sort((a, b) => b.demandas - a.demandas));
      console.log('Lista completa: PTP.ultimoPlano.avisos');
    }
  }

  async function simular() {
    const plano = await montarPlano();
    window.PTP.ultimoPlano = plano;
    mostrar(plano);
    const n = plano.acoes.filter((a) => a.acao === 'atualizar' || a.acao === 'criar').length;
    console.log(`%cSIMULAÇÃO: ${n} alteração(ões). Nada foi gravado. Para gravar: PTP.executar()`, 'color:#0a0;font-weight:bold');
    return plano;
  }

  async function executar() {
    const plano = await montarPlano();
    window.PTP.ultimoPlano = plano;
    mostrar(plano);
    const nDem = new Set(plano.acoes.filter((a) => a.acao === 'criar' || a.acao === 'atualizar').map((a) => a.demanda)).size;
    const nCriar = plano.acoes.filter((a) => a.acao === 'criar').length;
    const nAtual = plano.acoes.filter((a) => a.acao === 'atualizar').length;
    if (!nCriar && !nAtual) return console.log('Nada a fazer.');
    if (!window.confirm(`Robô PTP vai gravar em ${nDem} demanda(s):\n- criar ${nCriar} tarefa(s)\n- atualizar ${nAtual} tarefa(s)\n\nFiltro: ${CONFIG.filtroDemandas}${grupos.length ? ' | workstreams: ' + grupos.join(', ') : ''}\n\nConfirmar?`)) {
      return console.log('Cancelado. Nada foi gravado.');
    }
    // guarda os valores antigos das tarefas alteradas, para poder desfazer
    window.PTP.alteracoes = window.PTP.alteracoes || [];
    let ok = 0, erro = 0;
    for (const a of plano.acoes) {
      const resumo = Object.keys(a._mudar).map((c) => (c === CONFIG.campoTarefaPrazo ? a.prazoNovo
        : c === CONFIG.campoTarefaNome ? `nome "${a.nomeTarefa}"` : a.statusNovo)).join(' / ');
      try {
        if (a.acao === 'atualizar') {
          const antes = await api('GET', `${CONFIG.tabelaTarefa}/${a._tarefaId}?${qs({ sysparm_fields: Object.keys(a._mudar).join(',') })}`);
          await api('PATCH', `${CONFIG.tabelaTarefa}/${a._tarefaId}`, a._mudar);
          window.PTP.alteracoes.push({ tarefaId: a._tarefaId, tarefa: a.tarefa, demanda: a.demanda, antes });
          ok++; console.log(`✔ ${a.demanda} / ${a.tarefa} (${a.nomeTarefa}) -> ${resumo}`);
        } else if (a.acao === 'criar') {
          const nova = await api('POST', CONFIG.tabelaTarefa, {
            [CONFIG.campoTarefaDemanda]: a._demandaId,
            [CONFIG.campoTarefaNome]: a.nomeTarefa,
            ...a._mudar,
          });
          ok++; console.log(`✚ ${a.demanda} / ${nova.number} (${a.nomeTarefa}) criada -> ${resumo}`);
        }
      } catch (e) {
        erro++; console.error(`✖ ${a.demanda} / ${a.etapa}:`, e.message);
        if (/ 403 /.test(e.message)) { // sem permissão: não adianta continuar
          console.error('Parado: seu usuário não tem permissão para isso nessa tabela. Nada mais foi tentado.');
          break;
        }
      }
    }
    console.log(`%cConcluído: ${ok} gravado(s), ${erro} erro(s).`, 'color:#06c;font-weight:bold');
  }

  // Mostra todos os campos (nome técnico, valor, texto) de uma demanda e de suas tarefas
  async function lerDemanda(numero) {
    const buscar = (tabela) => api('GET', `${tabela}?${qs({ sysparm_query: 'number=' + numero, sysparm_display_value: 'all', sysparm_limit: 1 })}`).then((r) => r[0]);
    let d = await buscar(CONFIG.tabelaDemanda).catch(() => null) || await buscar('dmn_demand');
    // se o registro for de uma tabela filha, relê nela para trazer todos os campos
    const classe = d && val(d.sys_class_name);
    if (classe && classe !== CONFIG.tabelaDemanda) {
      console.log(`A demanda é da tabela "${classe}". Relendo nela...`);
      d = await buscar(classe);
    }
    return d;
  }

  // Procura um texto (ex.: 'fast') nos campos da demanda, para achar o nome técnico
  async function procurar(numero, texto) {
    const d = await lerDemanda(numero);
    if (!d) return console.warn('Demanda não encontrada:', numero);
    const t = norm(texto);
    const achados = Object.entries(d).filter(([k, v]) => norm(disp(v)).includes(t) || norm(val(v)).includes(t) || k.includes(t))
      .map(([k, v]) => ({ campo: k, valor: val(v), texto: disp(v) }));
    achados.length ? console.table(achados) : console.warn(`Nenhum campo contém "${texto}".`);
  }

  // ---------------- lista de demandas ----------------
  // Aceita texto colado do Excel, e-mail etc. (um por linha, vírgula, espaço...) ou um array.
  function usarLista(lista) {
    const texto = Array.isArray(lista) ? lista.join(' ') : String(lista || '');
    const numeros = [...new Set((texto.match(/DMN\d+/gi) || []).map((n) => n.toUpperCase()))];
    if (!numeros.length) throw new Error('Nenhum número DMN encontrado no texto informado.');
    grupos = [];
    CONFIG.filtroDemandas = 'numberIN' + numeros.join(',');
    console.log(`%cLista com ${numeros.length} demanda(s): ${numeros.join(', ')}`, 'color:#06c');
    return numeros;
  }

  // Abre uma caixa para colar a lista e já simula
  async function lista() {
    const texto = window.prompt('Cole aqui os números das demandas (DMN...), um por linha ou separados por vírgula:');
    if (!texto) return console.log('Cancelado.');
    usarLista(texto);
    await simular();
    console.log('%cConfira a tabela. Para gravar essas demandas: PTP.executar()', 'color:#0a0;font-weight:bold');
  }

  // Descobre a demanda que está aberta na tela (formulário da demanda)
  function demandaDaTela() {
    const frames = [window];
    try { const f = document.querySelector('iframe#gsft_main, iframe[name="gsft_main"]'); if (f && f.contentWindow) frames.push(f.contentWindow); } catch (e) { /* ignora */ }
    try { if (window.frames.gsft_main) frames.push(window.frames.gsft_main); } catch (e) { /* ignora */ }
    for (const w of frames) {
      try {
        if (w.g_form && w.g_form.getTableName && /demand/.test(w.g_form.getTableName())) {
          const id = w.g_form.getUniqueValue();
          if (id && id !== '-1') return id;
        }
      } catch (e) { /* ignora */ }
    }
    let url = window.location.href;
    for (let i = 0; i < 3; i++) { try { url = decodeURIComponent(url); } catch (e) { break; } }
    const m = url.match(/_demand\.do\?[^#]*?sys_id=([0-9a-f]{32})/i) || url.match(/(?:tsp2|dmn)_demand\/([0-9a-f]{32})/i);
    return m ? m[1] : null;
  }

  function usarTela() {
    const id = demandaDaTela();
    if (!id) throw new Error('Não achei a demanda aberta. Abra o formulário da demanda (clique no DMN...) e rode de novo.');
    grupos = [];
    CONFIG.filtroDemandas = 'sys_id=' + id;
    return id;
  }

  // Simula / grava a demanda que está aberta na tela
  const simularEsta = async () => { usarTela(); return simular(); };
  const executarEsta = async () => { usarTela(); return executar(); };

  // Por workstream principal (texto que aparece na coluna, ex.: 'PTP', 'ATR', 'INFRA')
  function usarGrupos(nomes) {
    grupos = nomes.flat().map(norm).filter(Boolean);
    if (!grupos.length) throw new Error('Informe ao menos um workstream, ex.: PTP.simularGrupo("PTP", "ATR", "INFRA")');
    CONFIG.filtroDemandas = 'active=true';
    console.log(`%cDemandas ativas dos workstreams: ${nomes.flat().join(', ')}`, 'color:#06c');
  }
  // o grupo fica valendo para o PTP.executar() seguinte (até usar lista / demanda da tela)
  const simularGrupo = async (...nomes) => { usarGrupos(nomes); return simular(); };
  const executarGrupo = async (...nomes) => { usarGrupos(nomes); return executar(); };
  const simularPTP = () => simularGrupo('plan_to_produce');
  const executarPTP = () => executarGrupo('plan_to_produce');

  // Lista os workstreams das demandas ativas, com a quantidade, para saber o nome a usar
  async function workstreams() {
    const ds = await api('GET', `${CONFIG.tabelaDemanda}?${qs({ sysparm_query: 'active=true', sysparm_display_value: 'all', sysparm_fields: `number,${CONFIG.campoWorkstream}`, sysparm_limit: 5000 })}`);
    const c = {};
    ds.forEach((d) => { const k = `${disp(d[CONFIG.campoWorkstream]) || '(vazio)'}|${val(d[CONFIG.campoWorkstream])}`; c[k] = (c[k] || 0) + 1; });
    console.table(Object.entries(c).map(([k, n]) => ({ workstream: k.split('|')[0], valor: k.split('|')[1], demandas: n })).sort((a, b) => b.demandas - a.demandas));
  }

  const simularLista = async (l) => { usarLista(l); return simular(); };
  const executarLista = async (l) => { usarLista(l); return executar(); };

  // DESFAZER: apaga as tarefas "01_..." a "09_..." criadas HOJE pelo seu usuário.
  //   PTP.desfazer()                                   -> só lista (não apaga)
  //   PTP.desfazer({ apagar: true })                   -> apaga todas
  //   PTP.desfazer({ apagar: true, manter: ['DMN0005426'] }) -> apaga, menos as dessas demandas
  async function desfazer(opcoes = {}) {
    const usuario = (window.g_user && window.g_user.userName) || (window.NOW && window.NOW.user_name) || 'javascript:gs.getUserName()';
    const lista = await api('GET', `${CONFIG.tabelaTarefa}?${qs({
      sysparm_query: `sys_created_by=${usuario}^sys_created_onONToday@javascript:gs.beginningOfToday()@javascript:gs.endOfToday()^${CONFIG.campoTarefaNome}STARTSWITH0`,
      sysparm_display_value: 'all',
      sysparm_fields: ['sys_id', 'number', CONFIG.campoTarefaDemanda, CONFIG.campoTarefaNome, 'sys_created_on'].join(','),
      sysparm_limit: 5000,
    })}`);
    const manter = (opcoes.manter || []).map((n) => n.toUpperCase());
    const alvo = lista.filter((t) => /^0[1-9]_/.test(disp(t[CONFIG.campoTarefaNome]))
      && !manter.includes(disp(t[CONFIG.campoTarefaDemanda]).toUpperCase()));
    const porDemanda = {};
    alvo.forEach((t) => { const d = disp(t[CONFIG.campoTarefaDemanda]); porDemanda[d] = (porDemanda[d] || 0) + 1; });
    console.log(`Tarefas criadas hoje por ${usuario} no padrão 0X_: ${alvo.length}`);
    console.table(Object.entries(porDemanda).map(([demanda, tarefas]) => ({ demanda, tarefas })));
    if (!opcoes.apagar) return console.log('%cNada foi apagado. Para apagar: PTP.desfazer({ apagar: true }) ou PTP.desfazer({ apagar: true, manter: ["DMN0005426"] })', 'color:#c60;font-weight:bold');
    if (!window.confirm(`APAGAR ${alvo.length} tarefa(s) de ${Object.keys(porDemanda).length} demanda(s)?`)) return console.log('Cancelado.');
    let ok = 0, erro = 0;
    for (const t of alvo) {
      try { await api('DELETE', `${CONFIG.tabelaTarefa}/${val(t.sys_id)}`); ok++; }
      catch (e) {
        erro++; console.error(`✖ ${disp(t.number)}:`, e.message);
        if (/ 403 /.test(e.message)) { console.error('Sem permissão para apagar. Parado.'); break; }
      }
    }
    console.log(`%cApagadas: ${ok}, erros: ${erro}.`, 'color:#06c;font-weight:bold');
  }

  // Volta o Prazo/Status das tarefas que JÁ EXISTIAM e foram alteradas nesta sessão (antes do F5)
  async function desfazerAlteracoes() {
    const h = (window.PTP.alteracoes || []);
    if (!h.length) return console.warn('Nenhuma alteração registrada nesta sessão (o histórico some com F5).');
    for (const x of h.reverse()) {
      try { await api('PATCH', `${CONFIG.tabelaTarefa}/${x.tarefaId}`, x.antes); console.log(`↩ ${x.demanda} / ${x.tarefa}`, x.antes); }
      catch (e) { console.error(`✖ ${x.tarefa}:`, e.message); }
    }
    window.PTP.alteracoes = [];
  }

  // Mostra as mudanças de Status que o robô consegue ler de uma demanda
  async function historico(numero) {
    const d = await lerDemanda(numero);
    if (!d) return console.warn('Demanda não encontrada:', numero);
    const t = transicoesManuais(numero) || await lerTransicoes(val(d.sys_id));
    if (diagnostico[val(d.sys_id)]) { console.log('O que cada fonte de histórico respondeu:'); console.table(diagnostico[val(d.sys_id)]); }
    if (!t) return console.warn('Não consegui ler o histórico. Copie as datas da tela de Atividades em PTP.CONFIG.historicoManual (veja o arquivo) ou será usada a data de criação.');
    console.log(`${numero}: criada em ${disp(d.sys_created_on)}. Mudanças de Status:`);
    console.table(t.map((x) => ({ data: br(x.data), valor: x.valor, etapa: x.idx >= 0 ? ETAPAS[x.idx] : '?? (desconhecida)' })));
  }

  // Lê tarefas já existentes e mostra qual campo aponta para a demanda (texto "DMN...")
  async function descobrirVinculo() {
    const ts = await api('GET', `${CONFIG.tabelaTarefa}?${qs({ sysparm_query: 'ORDERBYDESCsys_created_on', sysparm_display_value: 'all', sysparm_limit: 20 })}`);
    if (!ts.length) return console.warn(`Nenhuma tarefa existe ainda em ${CONFIG.tabelaTarefa}. Crie uma pelo botão Novo(a) e rode de novo.`);
    const contagem = {};
    ts.forEach((t) => Object.entries(t).forEach(([k, v]) => {
      if (/^DMN\d+/.test(String(disp(v)).trim()) && k !== 'number') {
        contagem[k] = contagem[k] || { campo: k, tarefas: 0, exemplo: disp(v) };
        contagem[k].tarefas++;
      }
    }));
    const lista = Object.values(contagem);
    if (!lista.length) return console.warn('Nenhum campo das tarefas mostra um número DMN. Me mande PTP.inspecionarTarefa() para olhar.');
    console.log(`Campos que apontam para uma demanda (em ${ts.length} tarefas lidas):`);
    console.table(lista);
    console.log(`Hoje o robô usa: CONFIG.campoTarefaDemanda = '${CONFIG.campoTarefaDemanda}'`);
  }

  // Mostra todos os campos da tarefa mais recente
  async function inspecionarTarefa() {
    const [t] = await api('GET', `${CONFIG.tabelaTarefa}?${qs({ sysparm_query: 'ORDERBYDESCsys_created_on', sysparm_display_value: 'all', sysparm_limit: 1 })}`);
    if (!t) return console.warn('Nenhuma tarefa encontrada.');
    console.table(Object.entries(t).filter(([, v]) => disp(v)).map(([k, v]) => ({ campo: k, valor: val(v), texto: disp(v) })));
  }

  async function inspecionar(numero) {
    const d = await lerDemanda(numero);
    if (!d) return console.warn('Demanda não encontrada:', numero);
    const linhas = (o) => Object.entries(o).filter(([, v]) => disp(v)).map(([k, v]) => ({ campo: k, valor: val(v), texto: disp(v) }));
    console.log('DEMANDA', numero); console.table(linhas(d));
    const ts = await api('GET', `${CONFIG.tabelaTarefa}?${qs({ sysparm_query: `${CONFIG.campoTarefaDemanda}=${val(d.sys_id)}`, sysparm_display_value: 'all', sysparm_limit: 5 })}`)
      .catch((e) => { console.warn('Não consegui ler tarefas:', e.message); return []; });
    ts.forEach((t) => { console.log('TAREFA', disp(t.number)); console.table(linhas(t)); });
    if (!ts.length) console.log('Nenhuma tarefa encontrada com', CONFIG.campoTarefaDemanda, '=', disp(d.number));
  }

  window.PTP = { CONFIG, DIAS, ETAPAS, NOMES_TAREFA, historico, workstreams, simularGrupo, executarGrupo, simularPTP, executarPTP, simularEsta, executarEsta, lista, simularLista, executarLista, simular, executar, inspecionar, procurar, descobrirVinculo, inspecionarTarefa, desfazer, desfazerAlteracoes };
  console.log('%cRobô PTP v27 (ANOTAÇÕES: etapa atual = data de entrada + tabela) carregado. Histórico: PTP.historico("DMN0001853") | Por workstream: PTP.workstreams() | PTP.simularGrupo("PTP","ATR","INFRA") / PTP.executarGrupo(...) | Com a demanda aberta: PTP.simularEsta() / PTP.executarEsta() | PTP.lista() -> cola as demandas e simula | PTP.executar() -> grava | PTP.desfazer()', 'color:#0a0;font-weight:bold');
})();
