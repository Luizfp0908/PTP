/*
 * Versão para o CONSOLE DO NAVEGADOR (F12 > Console), com você logado no SPM.
 * Usa a API REST do próprio ServiceNow com a sua sessão: cria só o que o seu
 * usuário já pode criar pela tela. Não precisa de perfil admin.
 *
 * 1. Abra o SPM numa tela clássica (ex.: a lista de demandas) e aperte F12 > Console.
 * 2. Cole este script inteiro e aperte Enter. Com SIMULAR = true nada é gravado.
 * 3. Confira o log; troque SIMULAR para false e cole de novo para criar.
 */
(async () => {
  const DEMANDAS = ['DMN0005475', 'DMN0005468', 'DMN0005469', 'DMN0005470'];
  const SIMULAR = true;
  const MODELO_DMN = 'DMN0004282';        // demanda que já tem as tarefas
  const MODELO_TSK = 'T2DMNTSK0001912';   // 01_Entrada da DMN0004282
  const MODELO_NOVO = 'T2DMNTSK0002046';  // tarefa com status "Novo", para copiar o valor do estado
  const ETAPAS = ['01_Entrada', '02_Detalhamento arquitetura', '03_Classificação',
    '04_Comitê de Arquitetura', '05_Validação Financeira', '06_Governança de TI',
    '07_Aprovação', '08_Gov Financeira', '09_Concluído'];

  // token da sessão (fica na janela principal ou no iframe da tela clássica)
  const ck = window.g_ck || document.querySelector('iframe#gsft_main')?.contentWindow?.g_ck
    || [...document.querySelectorAll('iframe')].map(f => { try { return f.contentWindow.g_ck } catch (e) { return null } }).find(Boolean);
  if (!ck) { console.error('Não achei o token da sessão (g_ck). Abra uma tela clássica do SPM, ex.: a lista tsp2_demand.do, e cole de novo.'); return; }

  const api = async (metodo, caminho, corpo) => {
    const r = await fetch('/api/now/table/' + caminho, {
      method: metodo, credentials: 'same-origin',
      headers: { 'Accept': 'application/json', 'Content-Type': 'application/json', 'X-UserToken': ck },
      body: corpo ? JSON.stringify(corpo) : undefined
    });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(metodo + ' ' + caminho + ' → ' + r.status + ' ' + JSON.stringify(j.error || j));
    return j.result;
  };
  const um = async (tabela, numero) => (await api('GET', `${tabela}?sysparm_query=number=${numero}&sysparm_limit=1`))[0];

  // 1. descobrir a tabela das tarefas e o campo que aponta para a demanda
  const modDmn = await um('tsp2_demand', MODELO_DMN);
  const t0 = await um('task', MODELO_TSK);
  if (!modDmn || !t0) { console.error('Não achei a demanda ou a tarefa modelo.'); return; }
  const tabela = t0.sys_class_name;
  const mod = (await api('GET', `${tabela}/${t0.sys_id}?sysparm_exclude_reference_link=true`));
  const campo = Object.keys(mod).find(k => mod[k] === modDmn.sys_id);
  const novo = await um(tabela, MODELO_NOVO);
  const estadoNovo = novo ? novo.state : null;
  console.log(`Tabela: ${tabela} | campo da demanda: ${campo} | estado Novo = ${estadoNovo}` + (SIMULAR ? ' | SIMULAÇÃO, nada será gravado' : ''));
  if (!campo) { console.error('Não achei o campo que liga a tarefa à demanda. Nada foi criado.'); return; }

  // 2. criar as etapas em cada demanda (pula as que já existem)
  for (const num of DEMANDAS) {
    const dm = await um('tsp2_demand', num);
    if (!dm) { console.warn(num + ': demanda não encontrada, pulei.'); continue; }
    const existentes = (await api('GET', `${tabela}?sysparm_query=${campo}=${dm.sys_id}&sysparm_fields=short_description&sysparm_limit=100`))
      .map(x => x.short_description);
    for (const etapa of ETAPAS) {
      if (existentes.includes(etapa)) { console.log(`${num} · ${etapa}: já existe, pulei.`); continue; }
      if (SIMULAR) { console.log(`${num} · ${etapa}: seria criada.`); continue; }
      const corpo = { [campo]: dm.sys_id, short_description: etapa };
      if (estadoNovo != null) corpo.state = estadoNovo;   // prazo fica em branco para o BP
      try { const c = await api('POST', tabela, corpo); console.log(`${num} · ${etapa}: criada ${c.number}`); }
      catch (e) { console.error(`${num} · ${etapa}: FALHOU`, e.message); }
    }
  }
  console.log('Fim.');
})();
