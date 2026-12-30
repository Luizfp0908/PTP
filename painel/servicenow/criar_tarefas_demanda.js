/*
 * Cria as 9 tarefas de etapa nas demandas listadas, sem prazo, para o BP preencher.
 *
 * Onde rodar: ServiceNow > System Definition > Scripts - Background
 *             (precisa de perfil admin; rode primeiro em homologação, se houver).
 *
 * Como funciona: copia a estrutura de uma tarefa que já existe (MODELO) para
 * descobrir sozinho a tabela das tarefas de demanda e o campo que liga a
 * tarefa à demanda ("Primário"). Não altera a demanda nem a tarefa modelo.
 *
 * 1. Preencha DEMANDAS com os números DMN das 4 demandas.
 * 2. Rode com SIMULAR = true e confira o log (nada é gravado).
 * 3. Troque para SIMULAR = false e rode de novo para criar as tarefas.
 */
var DEMANDAS = [
    'DMN0005475', // CTK – Modernização da Infraestrutura (BP Leonardo Timotio)
    'DMN0005468', // Gestão armazém de tintas Lages (BP Wagner Chaves)
    'DMN0005469', // Atendimentos e Ocorrências pelo Service Now (BP Leonardo Timotio)
    'DMN000XXXX'  // Substituição Parque de Impressoras Matriciais: troque pelo número (linha sem número é pulada)
];
var SIMULAR = true;
var MODELO = 'T2DMNTSK0001912'; // uma tarefa "01_Entrada" que já existe (da DMN0004282)

var ETAPAS = [
    '01_Entrada',
    '02_Detalhamento arquitetura',
    '03_Classificação',
    '04_Comitê de Arquitetura',
    '05_Validação Financeira',
    '06_Governança de TI',
    '07_Aprovação',
    '08_Gov Financeira',
    '09_Concluído'
];

// ---------- 1. descobrir tabela e campo "Primário" pela tarefa modelo ----------
var m = new GlideRecord('task');
m.addQuery('number', MODELO);
m.query();
if (!m.next()) {
    gs.info('ERRO: tarefa modelo ' + MODELO + ' não encontrada.');
} else {
    var TABELA = m.getValue('sys_class_name');
    var mod = new GlideRecord(TABELA);
    mod.get(m.getUniqueValue());

    // campo de referência da tarefa que aponta para uma demanda (tsp2_demand)
    var CAMPO = null;
    var campos = ['parent', 'u_primario', 'u_demand', 'demand', 'u_parent'];
    var els = mod.getElements();
    for (var i = 0; i < els.size(); i++) {
        var el = els.get(i);
        if (el.getED().getInternalType() == 'reference' && !el.nil() &&
            el.getReferenceTable() && el.getReferenceTable().indexOf('tsp2_demand') == 0) {
            campos.unshift(el.getName());
        }
    }
    for (var c = 0; c < campos.length; c++) {
        if (mod.isValidField(campos[c]) && !mod[campos[c]].nil()) { CAMPO = campos[c]; break; }
    }
    var ESTADO_NOVO = null; // valor do estado "Novo" na tabela de tarefas
    var ch = new GlideRecord('sys_choice');
    ch.addQuery('name', TABELA); ch.addQuery('element', 'state'); ch.addQuery('label', 'Novo');
    ch.addQuery('inactive', false); ch.query();
    if (ch.next()) ESTADO_NOVO = ch.getValue('value');

    gs.info('Tabela das tarefas: ' + TABELA + ' | campo da demanda: ' + CAMPO +
            ' | estado Novo = ' + ESTADO_NOVO + (SIMULAR ? ' | SIMULAÇÃO, nada será gravado' : ''));

    if (!CAMPO) {
        gs.info('ERRO: não achei o campo que liga a tarefa à demanda. Nada foi criado.');
    } else {
        // ---------- 2. criar as etapas em cada demanda ----------
        for (var d = 0; d < DEMANDAS.length; d++) {
            if (DEMANDAS[d].indexOf('X') > -1) { gs.info(DEMANDAS[d] + ': número não preenchido, pulei.'); continue; }
            var dm = new GlideRecord('tsp2_demand');
            if (!dm.get('number', DEMANDAS[d])) { gs.info(DEMANDAS[d] + ': demanda não encontrada, pulei.'); continue; }

            for (var e = 0; e < ETAPAS.length; e++) {
                var ja = new GlideRecord(TABELA);
                ja.addQuery(CAMPO, dm.getUniqueValue());
                ja.addQuery('short_description', ETAPAS[e]);
                ja.query();
                if (ja.hasNext()) { gs.info(DEMANDAS[d] + ' · ' + ETAPAS[e] + ': já existe, pulei.'); continue; }

                if (SIMULAR) { gs.info(DEMANDAS[d] + ' · ' + ETAPAS[e] + ': seria criada.'); continue; }

                var t = new GlideRecord(TABELA);
                t.initialize();
                t.setValue(CAMPO, dm.getUniqueValue());
                t.setValue('short_description', ETAPAS[e]);
                if (ESTADO_NOVO !== null) t.setValue('state', ESTADO_NOVO);
                // prazo (due_date) fica em branco para o BP preencher
                var id = t.insert();
                gs.info(DEMANDAS[d] + ' · ' + ETAPAS[e] + ': ' + (id ? 'criada ' + t.getValue('number') : 'FALHOU'));
            }
        }
    }
}
