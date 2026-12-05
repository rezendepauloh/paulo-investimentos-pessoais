import os
import streamlit as st
import pandas as pd
from src.database import db_manager
from src.services import sync_google_sheets_to_sqlite, sync_fundamental_data_from_yfinance
from src.utils.formatting import format_number
from src.utils.logger import get_logger

logger = get_logger("components", "sidebar")

def render_sidebar(current_page: str, df_holdings=None, df_orders=None, df_perf=None, df_receitas=None, df_despesas=None, df_dividendos=None):
    """
    Renderiza a barra lateral contextualizada especificamente para a página ativa.
    """
    with st.sidebar:
        if current_page == "visao_geral":
            _render_sidebar_visao_geral(df_holdings, df_orders, df_receitas, df_despesas, df_dividendos)
        elif current_page == "mural_financeiro":
            _render_sidebar_mural_financeiro(df_receitas, df_despesas)
        elif current_page == "desempenho":
            _render_sidebar_desempenho(df_perf)
        elif current_page == "extratos":
            _render_sidebar_extratos(df_receitas, df_despesas, df_dividendos, df_orders)
        elif current_page == "cartao_credito":
            _render_sidebar_cartao_credito(df_despesas)

        elif current_page == "fundamentalista":
            _render_sidebar_fundamentalista(df_holdings)
        elif current_page == "consultoria_ia":
            _render_sidebar_consultoria_ia()
        elif current_page == "importar_gastos":
            _render_sidebar_importar_gastos()
        elif current_page == "editor_planilhas":
            _render_sidebar_editor_planilhas()
        elif current_page == "configuracoes":
            _render_sidebar_configuracoes()
        else:
            _render_sidebar_default()

def _render_sidebar_visao_geral(df_holdings, df_orders, df_receitas, df_despesas, df_dividendos):
    st.header("📊 Visão Geral")
    st.caption("Filtros interativos e resumo executivo do patrimônio.")

    # 1. Modo Privacidade (Olho Mágico)
    modo_privacidade = st.toggle(
        "👁️ Modo Privacidade",
        value=st.session_state.get("vg_modo_privacidade", False),
        help="Oculte valores em R$ da tela para gravações e apresentações.",
        key="vg_toggle_privacidade"
    )
    st.session_state["vg_modo_privacidade"] = modo_privacidade

    st.markdown("---")
    st.subheader("🎛️ Filtros da Página")

    # 2. Filtro de Mês/Ano (Competência Orçamentária)
    all_months = set()
    if df_receitas is not None and not df_receitas.empty and "Recebido em" in df_receitas.columns:
        dt_r = pd.to_datetime(df_receitas["Recebido em"], errors="coerce").dropna()
        all_months.update(dt_r.dt.strftime("%m/%Y").tolist())
    if df_despesas is not None and not df_despesas.empty and "Gasto em" in df_despesas.columns:
        dt_d = pd.to_datetime(df_despesas["Gasto em"], errors="coerce").dropna()
        all_months.update(dt_d.dt.strftime("%m/%Y").tolist())
    if df_dividendos is not None and not df_dividendos.empty and "Recebido em" in df_dividendos.columns:
        dt_div = pd.to_datetime(df_dividendos["Recebido em"], errors="coerce").dropna()
        all_months.update(dt_div.dt.strftime("%m/%Y").tolist())

    sorted_months = sorted(list(all_months), key=lambda x: pd.to_datetime(x, format="%m/%Y"), reverse=True)
    month_options = ["Mais Recente (Automático)"] + sorted_months

    selected_month = st.selectbox(
        "🗓️ Competência (Mês/Ano):",
        options=month_options,
        index=0,
        help="Selecione o mês para analisar a poupança e o fluxo de caixa.",
        key="vg_select_mes_ano"
    )
    st.session_state["vg_filtro_mes_ano"] = selected_month

    # 3. Filtro por Classe de Ativos
    classes_disponiveis = []
    if df_holdings is not None and not df_holdings.empty and "tipo" in df_holdings.columns:
        classes_disponiveis = sorted(df_holdings["tipo"].dropna().unique().tolist())

    if classes_disponiveis:
        selected_classes = st.multiselect(
            "📈 Classes de Ativos:",
            options=classes_disponiveis,
            default=classes_disponiveis,
            help="Filtre os ativos exibidos nos gráficos e totalizadores de custódia.",
            key="vg_multiselect_classes"
        )
        st.session_state["vg_classes_selecionadas"] = selected_classes
    else:
        st.session_state["vg_classes_selecionadas"] = []

    # 4. Filtro de Gastos Essenciais vs Não Essenciais
    filtro_essencial = st.selectbox(
        "🏷️ Essencialidade de Gastos:",
        options=["Todos os Gastos", "Apenas Essenciais", "Apenas Não Essenciais"],
        index=0,
        key="vg_select_essencial"
    )
    st.session_state["vg_essencial_filtro"] = filtro_essencial

    st.markdown("---")

    # Resumo Patrimonial na Sidebar (respeitando privacidade e classes)
    if df_holdings is not None and not df_holdings.empty:
        active_classes = st.session_state.get("vg_classes_selecionadas", classes_disponiveis)
        df_h_filtered = df_holdings[df_holdings["tipo"].isin(active_classes)] if active_classes else df_holdings

        total_market = df_h_filtered["valor_atual"].sum()
        total_investido = df_h_filtered["total_investido"].sum() if "total_investido" in df_h_filtered.columns else 0.0
        lucro = total_market - total_investido
        retorno_pct = (lucro / total_investido * 100.0) if total_investido > 0 else 0.0

        st.subheader("💼 Resumo da Carteira")
        st.metric("Patrimônio Filtrado", format_number(total_market, is_currency=True, currency="BRL", mask_privacy=modo_privacidade))
        st.metric(
            "Lucro / Prejuízo",
            format_number(lucro, is_currency=True, currency="BRL", mask_privacy=modo_privacidade),
            delta=f"{retorno_pct:.2f}%" if not modo_privacidade else "•••%"
        )
        st.metric("Ativos em Exibição", len(df_h_filtered))

    st.markdown("---")
    st.subheader("🔄 Sincronização Rápida")
    last_sync = db_manager.get_last_sync_time()
    st.caption(f"🕒 Última sinc: **{last_sync if last_sync else 'Nunca'}**")
    
    from src.services.async_tasks import start_background_task, is_task_running
    sync_rodando = is_task_running("sync_sheets_background")
    
    if sync_rodando:
        st.button("⏳ Sincronizando Sheets...", disabled=True, use_container_width=True, key="btn_sync_sheets_running")
    else:
        if st.button("🔄 Sincronizar Sheets", use_container_width=True, type="primary", key="btn_sync_sheets_start"):
            def _sync_worker():
                sync_google_sheets_to_sqlite()
                # Limpa cache do streamlit
                from src.services.analytics import clear_bcb_cache
                clear_bcb_cache()

            start_background_task(
                "sync_sheets_background",
                _sync_worker,
                task_label="Sincronização Google Sheets"
            )
            st.toast("🚀 Sincronização iniciada em segundo plano!", icon="🔄")
            st.rerun()



def _render_sidebar_mural_financeiro(df_receitas, df_despesas):
    """Renderiza a barra lateral completa e organizada do Mural Financeiro da Casa."""
    from src.services.monthly_ledger import (
        format_month_label,
        get_available_months,
        get_month_filter_options,
    )

    st.header("🏠 Mural Financeiro")
    st.caption("Acompanhamento mensal da saúde financeira da casa.")

    if st.button("📘 Dossiê do Ano", use_container_width=True, type="primary", key="mural_btn_dossie_anual"):
        st.session_state["mural_open_annual_dossier"] = True

    st.markdown("---")

    incluir_proventos = st.session_state.get("mural_incluir_proventos", False)
    incluir_previsoes = st.session_state.get("mural_incluir_previsoes", True)
    meses_disponiveis = get_available_months(
        df_receitas,
        df_despesas,
        incluir_proventos=incluir_proventos,
        incluir_previsoes=incluir_previsoes,
    )

    if meses_disponiveis:
        mes_atual_calendario = pd.Timestamp.now().strftime("%m/%Y")
        default_mes = mes_atual_calendario if mes_atual_calendario in meses_disponiveis else meses_disponiveis[0]
        saved_mes = st.session_state.get("mural_mes_ano", default_mes)
        if saved_mes not in meses_disponiveis:
            saved_mes = default_mes

        idx_sel = meses_disponiveis.index(saved_mes)
        mes_sel = st.selectbox(
            "🗓️ Mês de Referência:",
            options=meses_disponiveis,
            index=idx_sel,
            format_func=format_month_label,
            help="Selecione o mês que deseja visualizar no mural.",
            key="mural_select_mes_ano",
        )
        st.session_state["mural_mes_ano"] = mes_sel
    else:
        st.info("Nenhum mês disponível nos lançamentos.")
        st.session_state["mural_mes_ano"] = ""
        mes_sel = ""

    # 1. Realizado vs. Previsto
    escopo_opcoes = [
        "Mês completo (Realizado + Previsto)",
        "Somente Realizados (já pago/recebido)",
    ]
    escopo_sel = st.selectbox(
        "⏱️ Escopo dos Lançamentos:",
        options=escopo_opcoes,
        index=0,
        help="Alterne entre o mês inteiro (incluindo agendados/parcelas) ou apenas o que já caiu/saiu.",
        key="mural_select_escopo",
    )
    st.session_state["mural_somente_realizados"] = escopo_sel.startswith("Somente Realizados")

    # 2. Busca rápida e Tipo
    busca_txt = st.text_input(
        "🔍 Buscar Lançamento:",
        value=st.session_state.get("mural_busca", ""),
        placeholder="Ex: Mercado, Aluguel, Salário...",
        key="mural_input_busca",
    )
    st.session_state["mural_busca"] = busca_txt

    tipo_sel = st.selectbox(
        "🔄 Tipo:",
        options=["Todos", "Somente Receitas", "Somente Despesas"],
        index=0,
        key="mural_select_tipo",
    )
    st.session_state["mural_tipo_filtro"] = tipo_sel

    # 3. Filtros Avançados (Categoria, Conta, Essencialidade, Fixo/Variável)
    filter_opts = (
        get_month_filter_options(df_receitas, df_despesas, mes_sel, incluir_proventos=incluir_proventos)
        if mes_sel
        else {"categorias": [], "contas": []}
    )
    with st.expander("🎛️ Categoria, Conta & Natureza", expanded=False):
        cats_sel = st.multiselect(
            "🏷️ Categorias:",
            options=filter_opts["categorias"],
            default=[],
            placeholder="Todas as categorias",
            key=f"mural_multiselect_cats_{mes_sel}",
        )
        st.session_state["mural_categorias_filtro"] = cats_sel

        contas_sel = st.multiselect(
            "💳 Conta / Cartão:",
            options=filter_opts["contas"],
            default=[],
            placeholder="Todas as contas",
            key=f"mural_multiselect_contas_{mes_sel}",
        )
        st.session_state["mural_contas_filtro"] = contas_sel

        ess_sel = st.selectbox(
            "🎯 Essencialidade (Despesas):",
            options=["Todos", "Apenas Essenciais", "Apenas Não Essenciais"],
            index=0,
            key="mural_select_essencial",
        )
        st.session_state["mural_essencial_filtro"] = ess_sel

        fixo_sel = st.selectbox(
            "⚙️ Natureza (Despesas):",
            options=["Todos", "Apenas Fixos", "Apenas Variáveis"],
            index=0,
            key="mural_select_fixo",
        )
        st.session_state["mural_fixo_filtro"] = fixo_sel

    # 4. Saldo Inicial & Meta do Casal
    with st.expander("💰 Saldo Inicial & Meta do Casal", expanded=False):
        saldo_modo = st.selectbox(
            "🏦 Saldo Inicial do Mês:",
            options=[
                "Zerar no início do mês (R$ 0,00)",
                "Trazer saldo do mês anterior (Auto)",
                "Informar valor manual",
            ],
            index=0,
            help="Define de quanto parte a coluna Saldo na primeira linha do mês.",
            key="mural_select_saldo_modo",
        )
        st.session_state["mural_saldo_inicial_modo"] = saldo_modo

        if saldo_modo == "Informar valor manual":
            saldo_manual = st.number_input(
                "Valor inicial (R$):",
                value=float(st.session_state.get("mural_saldo_inicial_manual", 0.0)),
                step=100.0,
                format="%.2f",
                key="mural_input_saldo_manual",
            )
            st.session_state["mural_saldo_inicial_manual"] = saldo_manual

        st.markdown("---")
        meta_modo = st.selectbox(
            "🎯 Meta / Teto Mensal:",
            options=[
                "Desativada",
                "Meta de Poupança (% da renda)",
                "Teto Mensal de Gastos (R$)",
            ],
            index=0,
            help="Exibe uma barra de progresso acima da tabela para acompanhar o limite do mês.",
            key="mural_select_meta_modo",
        )
        st.session_state["mural_meta_modo"] = meta_modo

        if meta_modo == "Meta de Poupança (% da renda)":
            meta_pct = st.slider(
                "Poupar pelo menos (%):",
                min_value=5,
                max_value=70,
                value=int(st.session_state.get("mural_meta_poupanca_pct", 20)),
                step=5,
                key="mural_slider_meta_pct",
            )
            st.session_state["mural_meta_poupanca_pct"] = meta_pct
        elif meta_modo == "Teto Mensal de Gastos (R$)":
            teto_val = st.number_input(
                "Teto de Gastos (R$):",
                min_value=0.0,
                value=float(st.session_state.get("mural_teto_gastos", 5000.0)),
                step=250.0,
                format="%.2f",
                key="mural_input_teto_gastos",
            )
            st.session_state["mural_teto_gastos"] = teto_val

    st.markdown("---")

    modo_privacidade = st.toggle(
        "👁️ Modo Privacidade",
        value=st.session_state.get("mural_modo_privacidade", False),
        help="Oculte os valores em R$ da tabela e dos cartões.",
        key="mural_toggle_privacidade",
    )
    st.session_state["mural_modo_privacidade"] = modo_privacidade

    incluir_prev_novo = st.toggle(
        "🔮 Projetar Contas Fixas & Parcelados",
        value=incluir_previsoes,
        help="Projeta automaticamente contas fixas da casa (com reajuste INCC no apartamento) e parcelas futuras do cartão ainda não importadas no mês.",
        key="mural_toggle_previsoes",
    )
    if incluir_prev_novo != incluir_previsoes:
        st.session_state["mural_incluir_previsoes"] = incluir_prev_novo
        st.rerun()

    incluir_prov_novo = st.toggle(
        "📈 Incluir Proventos / Dividendos",
        value=incluir_proventos,
        help="Inclui dividendos, rendimentos de FIIs e juros como entradas do mês.",
        key="mural_toggle_proventos",
    )
    if incluir_prov_novo != incluir_proventos:
        st.session_state["mural_incluir_proventos"] = incluir_prov_novo
        st.rerun()


def _render_sidebar_desempenho(df_perf):
    st.header("📈 Desempenho")
    st.caption("Filtros e métricas da curva de rentabilidade ponderada pelo tempo (TWR).")

    # 1. Seletor de Período Temporal
    periodos = ["Desde o início", "Últimos 12 meses", "Últimos 6 meses", "Último mês"]
    current_period = st.session_state.get("perf_periodo", "Desde o início")
    default_p_idx = periodos.index(current_period) if current_period in periodos else 0

    selected_period = st.selectbox(
        "🗓️ Período de Análise:",
        options=periodos,
        index=default_p_idx,
        help="Filtre a janela de tempo da evolução patrimonial.",
        key="perf_select_periodo"
    )
    st.session_state["perf_periodo"] = selected_period

    # 2. Seletor de Benchmarks para Comparar (Multi-select)
    benchmarks_disponiveis = [
        "CDI",
        "IPCA (Inflação)",
        "IPCA + 6%",
        "Ibovespa",
        "S&P 500"
    ]
    current_selected_bench = st.session_state.get("perf_benchmarks_selecionados", benchmarks_disponiveis)

    selected_benchmarks = st.multiselect(
        "📊 Benchmarks Visíveis:",
        options=benchmarks_disponiveis,
        default=current_selected_bench,
        help="Ligue ou desligue curvas de comparação específicas no gráfico.",
        key="perf_multiselect_benchmarks"
    )
    st.session_state["perf_benchmarks_selecionados"] = selected_benchmarks

    st.markdown("---")

    # 3. Monitoramento da API do Banco Central (BCB) com Alerta e Botão de Retry
    cdi_status = st.session_state.get("bcb_cdi_status", "OK")
    ipca_status = st.session_state.get("bcb_ipca_status", "OK")
    has_bcb_issue = ("TIMEOUT" in str(cdi_status) or "TIMEOUT" in str(ipca_status))

    st.subheader("🏦 API Banco Central (BCB)")
    if has_bcb_issue:
        st.warning("⚠️ **Aviso de Conexão:** A API do Banco Central sofreu timeout e está exibindo valores com taxa estimada. Clique abaixo para tentar novamente.")
    else:
        st.caption("🟢 Séries do SGS/BCB sincronizadas.")

    if st.button("🔄 Atualizar CDI/IPCA (BCB)", use_container_width=True, type="primary" if has_bcb_issue else "secondary"):
        with st.spinner("Consultando API do Banco Central e recalculando rentabilidade..."):
            try:
                from src.services import clear_bcb_cache, get_historical_performance
                from src.services.async_tasks import set_task_result
                clear_bcb_cache()
                
                # Se ordens estiverem disponíveis no session_state, recalcula imediatamente a performance
                df_orders_ref = st.session_state.get("df_orders")
                if df_orders_ref is not None and not df_orders_ref.empty:
                    novo_df_perf = get_historical_performance(df_orders_ref)
                    set_task_result("calculo_performance", novo_df_perf)
                    st.session_state["df_perf"] = novo_df_perf
                    
                st.success("✅ Séries do Banco Central e curvas de rentabilidade atualizadas!")
                st.rerun()
            except Exception as e:
                st.error(f"Erro ao atualizar: {e}")

    st.markdown("---")

    if df_perf is not None and not df_perf.empty:
        st.subheader("⚡ Resumo da Carteira")
        col_ret = [c for c in df_perf.columns if "Retorno Carteira" in c]
        if col_ret:
            ret_total = df_perf[col_ret[0]].iloc[-1]
            st.metric("Rentabilidade Histórica Acumulada", f"{ret_total:.2f}%")


def _render_sidebar_extratos(df_receitas, df_despesas, df_dividendos, df_orders):
    current_subtab = st.query_params.get("subtab", "receitas")
    
    st.header("📑 Extratos")
    
    # 1. Modo Privacidade para os Extratos
    modo_privacidade = st.toggle(
        "👁️ Modo Privacidade",
        value=st.session_state.get("ext_modo_privacidade", False),
        help="Oculte valores em R$ da tabela e dos totalizadores.",
        key="ext_toggle_privacidade"
    )
    st.session_state["ext_modo_privacidade"] = modo_privacidade
    st.markdown("---")

    # ==========================================
    # FILTROS PARA SUBABA: RECEITAS
    # ==========================================
    if current_subtab == "receitas":
        st.subheader("🪙 Filtros: Receitas")
        
        # Filtra para obter apenas receitas não-patrimoniais
        df_rec_base = df_receitas.copy() if df_receitas is not None else pd.DataFrame()
        if not df_rec_base.empty and "Categoria" in df_rec_base.columns:
            from src.tabs.extratos import CATEGORIAS_PROVENTOS
            df_rec_base = df_rec_base[~df_rec_base["Categoria"].isin(CATEGORIAS_PROVENTOS)]
            
        busca_rec = st.text_input("🔍 Buscar Lançamento:", value=st.session_state.get("ext_rec_busca", ""), key="ext_rec_input_busca")
        st.session_state["ext_rec_busca"] = busca_rec

        cat_opcoes = ["Todas"]
        if not df_rec_base.empty and "Categoria" in df_rec_base.columns:
            cat_opcoes += sorted(df_rec_base["Categoria"].dropna().unique().tolist())
        cat_sel = st.selectbox("🏷️ Categoria:", options=cat_opcoes, key="ext_rec_select_cat")
        st.session_state["ext_rec_cat"] = cat_sel

        mes_opcoes = ["Todos"]
        if not df_rec_base.empty and "Recebido em" in df_rec_base.columns:
            dt_r = pd.to_datetime(df_rec_base["Recebido em"], errors="coerce").dropna()
            m_sorted = sorted(dt_r.dt.strftime("%m/%Y").unique().tolist(), key=lambda x: pd.to_datetime(x, format="%m/%Y"), reverse=True)
            mes_opcoes += m_sorted
        mes_sel = st.selectbox("🗓️ Mês/Ano:", options=mes_opcoes, key="ext_rec_select_mes")
        st.session_state["ext_rec_mes"] = mes_sel

    # ==========================================
    # FILTROS PARA SUBABA: DESPESAS
    # ==========================================
    elif current_subtab == "despesas":
        st.subheader("💸 Filtros: Despesas")
        df_desp_base = df_despesas.copy() if df_despesas is not None else pd.DataFrame()

        busca_desp = st.text_input("🔍 Buscar Lançamento:", value=st.session_state.get("ext_desp_busca", ""), key="ext_desp_input_busca")
        st.session_state["ext_desp_busca"] = busca_desp

        cat_opcoes = ["Todas"]
        if not df_desp_base.empty and "Categoria" in df_desp_base.columns:
            cat_opcoes += sorted(df_desp_base["Categoria"].dropna().unique().tolist())
        cat_sel = st.selectbox("🏷️ Categoria:", options=cat_opcoes, key="ext_desp_select_cat")
        st.session_state["ext_desp_cat"] = cat_sel

        fixo_opcoes = ["Todos"]
        if not df_desp_base.empty and "Fixo vs. Variável" in df_desp_base.columns:
            fixo_opcoes += sorted(df_desp_base["Fixo vs. Variável"].dropna().unique().tolist())
        fixo_sel = st.selectbox("⚙️ Fixo vs. Variável:", options=fixo_opcoes, key="ext_desp_select_fixo")
        st.session_state["ext_desp_fixo"] = fixo_sel

        essencial_opcoes = ["Todos"]
        if not df_desp_base.empty and "Essencial vs. Não Essencial" in df_desp_base.columns:
            essencial_opcoes += sorted(df_desp_base["Essencial vs. Não Essencial"].dropna().unique().tolist())
        ess_sel = st.selectbox("🎯 Essencial vs. Não Essencial:", options=essencial_opcoes, key="ext_desp_select_ess")
        st.session_state["ext_desp_ess"] = ess_sel

        mes_opcoes = ["Todos"]
        if not df_desp_base.empty and "Gasto em" in df_desp_base.columns:
            dt_d = pd.to_datetime(df_desp_base["Gasto em"], errors="coerce").dropna()
            m_sorted = sorted(dt_d.dt.strftime("%m/%Y").unique().tolist(), key=lambda x: pd.to_datetime(x, format="%m/%Y"), reverse=True)
            mes_opcoes += m_sorted
        mes_sel = st.selectbox("🗓️ Mês/Ano:", options=mes_opcoes, key="ext_desp_select_mes")
        st.session_state["ext_desp_mes"] = mes_sel

    # ==========================================
    # FILTROS PARA SUBABA: DIVIDENDOS
    # ==========================================
    elif current_subtab == "dividendos":
        st.subheader("📈 Filtros: Proventos")
        df_div_base = df_dividendos.copy() if df_dividendos is not None else pd.DataFrame()
        col_ativo = "Ativo" if "Ativo" in df_div_base.columns else ("Nome" if "Nome" in df_div_base.columns else None)

        ativo_opcoes = ["Todos"]
        if not df_div_base.empty and col_ativo:
            ativo_opcoes += sorted(df_div_base[col_ativo].dropna().unique().tolist())
        ativo_sel = st.selectbox("🏢 Ativo / Ticker:", options=ativo_opcoes, key="ext_div_select_ativo")
        st.session_state["ext_div_ativo"] = ativo_sel

        cat_opcoes = ["Todas"]
        if not df_div_base.empty and "Categoria" in df_div_base.columns:
            cat_opcoes += sorted(df_div_base["Categoria"].dropna().unique().tolist())
        cat_sel = st.selectbox("🏷️ Tipo de Provento:", options=cat_opcoes, key="ext_div_select_cat")
        st.session_state["ext_div_cat"] = cat_sel

        mes_opcoes = ["Todos"]
        if not df_div_base.empty and "Recebido em" in df_div_base.columns:
            dt_div = pd.to_datetime(df_div_base["Recebido em"], errors="coerce").dropna()
            m_sorted = sorted(dt_div.dt.strftime("%m/%Y").unique().tolist(), key=lambda x: pd.to_datetime(x, format="%m/%Y"), reverse=True)
            mes_opcoes += m_sorted
        mes_sel = st.selectbox("🗓️ Mês/Ano:", options=mes_opcoes, key="ext_div_select_mes")
        st.session_state["ext_div_mes"] = mes_sel

    # ==========================================
    # FILTROS PARA SUBABA: ORDENS
    # ==========================================
    elif current_subtab == "ordens":
        st.subheader("📊 Filtros: Ordens")
        df_ord_base = df_orders.copy() if df_orders is not None else pd.DataFrame()

        ativo_opcoes = ["Todos"]
        if not df_ord_base.empty and "Papel" in df_ord_base.columns:
            ativo_opcoes += sorted(df_ord_base["Papel"].dropna().unique().tolist())
        ativo_sel = st.selectbox("🏢 Papel / Ticker:", options=ativo_opcoes, key="ext_ord_select_ativo")
        st.session_state["ext_ord_ativo"] = ativo_sel

        acao_opcoes = ["Todos"]
        if not df_ord_base.empty and "Compra/Venda" in df_ord_base.columns:
            acao_opcoes += sorted(df_ord_base["Compra/Venda"].dropna().unique().tolist())
        acao_sel = st.selectbox("🔄 Operação:", options=acao_opcoes, key="ext_ord_select_acao")
        st.session_state["ext_ord_acao"] = acao_sel

        tipo_opcoes = ["Todos"]
        if not df_ord_base.empty and "Tipo" in df_ord_base.columns:
            tipo_opcoes += sorted(df_ord_base["Tipo"].dropna().unique().tolist())
        tipo_sel = st.selectbox("📈 Tipo de Ativo:", options=tipo_opcoes, key="ext_ord_select_tipo")
        st.session_state["ext_ord_tipo"] = tipo_sel

        setor_opcoes = ["Todos"]
        if not df_ord_base.empty and "Setor Econômico" in df_ord_base.columns:
            setor_opcoes += sorted(df_ord_base["Setor Econômico"].dropna().unique().tolist())
        setor_sel = st.selectbox("🏭 Setor Econômico:", options=setor_opcoes, key="ext_ord_select_setor")
        st.session_state["ext_ord_setor"] = setor_sel

        mes_opcoes = ["Todos"]
        if not df_ord_base.empty and "data envio" in df_ord_base.columns:
            dt_ord = pd.to_datetime(df_ord_base["data envio"], errors="coerce").dropna()
            m_sorted = sorted(dt_ord.dt.strftime("%m/%Y").unique().tolist(), key=lambda x: pd.to_datetime(x, format="%m/%Y"), reverse=True)
            mes_opcoes += m_sorted
        mes_sel = st.selectbox("🗓️ Mês/Ano:", options=mes_opcoes, key="ext_ord_select_mes")
        st.session_state["ext_ord_mes"] = mes_sel


def _render_sidebar_cartao_credito(df_despesas):
    current_subtab = st.query_params.get("subtab_cartao", "visao_geral")

    st.header("💳 Cartão & Parcelas")
    st.caption("Filtros para previsão e acompanhamento de parcelas futuras.")

    # 1. Modo Privacidade Global do Cartão
    modo_privacidade = st.toggle(
        "👁️ Modo Privacidade",
        value=st.session_state.get("cartao_modo_privacidade", False),
        help="Oculte valores em R$ da tela de parcelas para apresentações.",
        key="cartao_toggle_privacidade"
    )
    st.session_state["cartao_modo_privacidade"] = modo_privacidade

    st.markdown("---")

    # ==========================================
    # FILTROS PARA SUBABA: VISÃO GERAL
    # ==========================================
    if current_subtab == "visao_geral":
        st.subheader("📊 Filtros: Visão Geral")

        # Busca por estabelecimento
        busca_vg = st.text_input(
            "🔍 Buscar Compra / Loja:",
            value=st.session_state.get("cartao_vg_busca", ""),
            help="Filtre compras pelo nome (ex: Shopee, Arezzo, Nuuvem)",
            key="cartao_vg_input_busca"
        )
        st.session_state["cartao_vg_busca"] = busca_vg

        # Filtro de Categoria
        categorias_disponiveis = ["Todas as Categorias"]
        if df_despesas is not None and not df_despesas.empty:
            col_cat = "Categoria" if "Categoria" in df_despesas.columns else "categoria"
            if col_cat in df_despesas.columns:
                cats = df_despesas[col_cat].dropna().unique().tolist()
                categorias_disponiveis += sorted(cats)

        cat_sel = st.selectbox(
            "🏷️ Categoria de Despesa:",
            options=categorias_disponiveis,
            index=0,
            key="cartao_vg_select_categoria"
        )
        st.session_state["cartao_vg_categoria"] = cat_sel

        st.caption("💡 O gráfico de decaimento, as métricas e os destaques refletem os filtros selecionados.")

    # ==========================================
    # FILTROS PARA SUBABA: COMPRAS ATIVAS
    # ==========================================
    elif current_subtab == "compras_ativas":
        st.subheader("🛒 Filtros: Compras Ativas")

        busca_ativas = st.text_input(
            "🔍 Buscar Compra / Loja:",
            value=st.session_state.get("cartao_ativas_busca", ""),
            help="Filtre compras ativas pelo nome",
            key="cartao_ativas_input_busca"
        )
        st.session_state["cartao_ativas_busca"] = busca_ativas

        categorias_disponiveis = ["Todas as Categorias"]
        if df_despesas is not None and not df_despesas.empty:
            col_cat = "Categoria" if "Categoria" in df_despesas.columns else "categoria"
            if col_cat in df_despesas.columns:
                cats = df_despesas[col_cat].dropna().unique().tolist()
                categorias_disponiveis += sorted(cats)

        cat_ativas = st.selectbox(
            "🏷️ Categoria:",
            options=categorias_disponiveis,
            index=0,
            key="cartao_ativas_select_cat"
        )
        st.session_state["cartao_ativas_categoria"] = cat_ativas

    # ==========================================
    # FILTROS PARA SUBABA: TÉRMINO DE PARCELAS & ALÍVIO
    # ==========================================
    elif current_subtab == "finalizacoes_mes":
        st.subheader("🏁 Filtros: Término de Parcelas")

        # 1. Seletor do Mês de Término
        from src.services.credit_card_projection import calculate_credit_card_projections
        projections_side = calculate_credit_card_projections(df_despesas)
        df_ativas_side = projections_side.get("compras_ativas", pd.DataFrame())

        meses_termino_opcoes = []
        meses_termino_labels = []

        if not df_ativas_side.empty:
            df_term_calc = df_ativas_side.copy()
            df_term_calc["ano_mes_termino"] = pd.to_datetime(df_term_calc["data_termino"]).dt.strftime("%Y-%m")
            meses_termino_opcoes = sorted(df_term_calc["ano_mes_termino"].unique().tolist())

            meses_pt = {
                1: "Janeiro", 2: "Fevereiro", 3: "Março", 4: "Abril",
                5: "Maio", 6: "Junho", 7: "Julho", 8: "Agosto",
                9: "Setembro", 10: "Outubro", 11: "Novembro", 12: "Dezembro"
            }
            for ym in meses_termino_opcoes:
                dt_ym = pd.to_datetime(ym + "-01")
                nome_formatado = f"{meses_pt.get(dt_ym.month, dt_ym.strftime('%B'))}/{dt_ym.year}"
                qtd_enc = len(df_term_calc[df_term_calc["ano_mes_termino"] == ym])
                sufixo_qtd = f"{qtd_enc} compra" if qtd_enc == 1 else f"{qtd_enc} compras"
                meses_termino_labels.append(f"{nome_formatado} ({sufixo_qtd})")

        if meses_termino_opcoes:
            cur_saved_term = st.session_state.get("cartao_term_mes", meses_termino_opcoes[0])
            def_idx = meses_termino_opcoes.index(cur_saved_term) if cur_saved_term in meses_termino_opcoes else 0

            idx_sel_term = st.selectbox(
                "📅 Mês de Término:",
                range(len(meses_termino_opcoes)),
                index=def_idx,
                format_func=lambda i: meses_termino_labels[i],
                key="cartao_sel_termino_mes"
            )
            st.session_state["cartao_term_mes"] = meses_termino_opcoes[idx_sel_term]
        else:
            st.caption("Nenhum mês de término disponível.")

        # 2. Busca por estabelecimento
        busca_term = st.text_input(
            "🔍 Buscar Compra / Loja:",
            value=st.session_state.get("cartao_term_busca", ""),
            help="Filtre compras que finalizam pelo nome",
            key="cartao_term_input_busca"
        )
        st.session_state["cartao_term_busca"] = busca_term

        # 3. Categoria
        categorias_disponiveis = ["Todas as Categorias"]
        if df_despesas is not None and not df_despesas.empty:
            col_cat = "Categoria" if "Categoria" in df_despesas.columns else "categoria"
            if col_cat in df_despesas.columns:
                cats = df_despesas[col_cat].dropna().unique().tolist()
                categorias_disponiveis += sorted(cats)

        cat_term = st.selectbox(
            "🏷️ Categoria:",
            options=categorias_disponiveis,
            index=0,
            key="cartao_term_select_cat"
        )
        st.session_state["cartao_term_categoria"] = cat_term

    # ==========================================
    # FILTROS PARA SUBABA: CRONOGRAMA MENSAL
    # ==========================================
    elif current_subtab == "detalhes_mensais":
        st.subheader("📅 Filtros: Cronograma Mensal")

        # 1. Seletor do Mês de Referência
        from src.services.credit_card_projection import calculate_credit_card_projections
        projections_side = calculate_credit_card_projections(df_despesas)
        df_detalhes_side = projections_side.get("detalhes_futuros", pd.DataFrame())

        meses_cron_opcoes = []
        meses_cron_labels = []

        if not df_detalhes_side.empty:
            meses_cron_opcoes = sorted(df_detalhes_side["ano_mes"].unique().tolist())
            meses_pt = {
                1: "Janeiro", 2: "Fevereiro", 3: "Março", 4: "Abril",
                5: "Maio", 6: "Junho", 7: "Julho", 8: "Agosto",
                9: "Setembro", 10: "Outubro", 11: "Novembro", 12: "Dezembro"
            }
            for ym in meses_cron_opcoes:
                dt_ym = pd.to_datetime(ym + "-01")
                nome_formatado = f"{meses_pt.get(dt_ym.month, dt_ym.strftime('%B'))}/{dt_ym.year}"
                qtd_parc = len(df_detalhes_side[df_detalhes_side["ano_mes"] == ym])
                sufixo_parc = f"{qtd_parc} parcela" if qtd_parc == 1 else f"{qtd_parc} parcelas"
                meses_cron_labels.append(f"{nome_formatado} ({sufixo_parc})")

        if meses_cron_opcoes:
            cur_saved_cron = st.session_state.get("cartao_cron_mes", meses_cron_opcoes[0])
            def_idx = meses_cron_opcoes.index(cur_saved_cron) if cur_saved_cron in meses_cron_opcoes else 0

            idx_sel_cron = st.selectbox(
                "📅 Mês de Referência:",
                range(len(meses_cron_opcoes)),
                index=def_idx,
                format_func=lambda i: meses_cron_labels[i],
                key="cartao_sel_cronograma_mes"
            )
            st.session_state["cartao_cron_mes"] = meses_cron_opcoes[idx_sel_cron]
        else:
            st.caption("Nenhum mês futuro no cronograma.")

        # 2. Busca por estabelecimento
        busca_cron = st.text_input(
            "🔍 Buscar Estabelecimento:",
            value=st.session_state.get("cartao_cron_busca", ""),
            help="Filtre parcelas pelo nome",
            key="cartao_cron_input_busca"
        )
        st.session_state["cartao_cron_busca"] = busca_cron

        # 3. Categoria
        categorias_disponiveis = ["Todas as Categorias"]
        if df_despesas is not None and not df_despesas.empty:
            col_cat = "Categoria" if "Categoria" in df_despesas.columns else "categoria"
            if col_cat in df_despesas.columns:
                cats = df_despesas[col_cat].dropna().unique().tolist()
                categorias_disponiveis += sorted(cats)

        cat_cron = st.selectbox(
            "🏷️ Categoria:",
            options=categorias_disponiveis,
            index=0,
            key="cartao_cron_select_cat"
        )
        st.session_state["cartao_cron_categoria"] = cat_cron

    # ==========================================
    # FILTROS PARA SUBABA: HISTÓRICO QUITADAS
    # ==========================================
    elif current_subtab == "historico_quitadas":
        st.subheader("🏁 Filtros: Compras Quitadas")

        busca_quit = st.text_input(
            "🔍 Buscar Compra / Loja:",
            value=st.session_state.get("cartao_quit_busca", ""),
            help="Filtre compras quitadas pelo nome",
            key="cartao_quit_input_busca"
        )
        st.session_state["cartao_quit_busca"] = busca_quit

        categorias_disponiveis = ["Todas as Categorias"]
        if df_despesas is not None and not df_despesas.empty:
            col_cat = "Categoria" if "Categoria" in df_despesas.columns else "categoria"
            if col_cat in df_despesas.columns:
                cats = df_despesas[col_cat].dropna().unique().tolist()
                categorias_disponiveis += sorted(cats)

        cat_quit = st.selectbox(
            "🏷️ Categoria:",
            options=categorias_disponiveis,
            index=0,
            key="cartao_quit_select_cat"
        )
        st.session_state["cartao_quit_categoria"] = cat_quit

    st.markdown("---")
    st.caption("💡 As parcelas futuras são projetadas automaticamente a partir do histórico de faturas faturadas.")



def _render_sidebar_fundamentalista(df_holdings):
    st.header("🔍 Fundamentalista")
    st.caption("Demonstrativos e indicadores das empresas da carteira.")

    if df_holdings is None or df_holdings.empty:
        st.info("Nenhum ativo em carteira.")
        return

    # Extrai ativos elegíveis para análise fundamentalista
    from src.services import is_valid_yfinance_ticker, sync_fundamental_data_from_yfinance
    ativos_elegiveis = []
    for ticker in sorted(df_holdings["ticker"].unique()):
        tipo_ativo = df_holdings[df_holdings["ticker"] == ticker]["tipo"].iloc[0]
        if is_valid_yfinance_ticker(ticker, tipo_ativo):
            ativos_elegiveis.append(ticker)

    if not ativos_elegiveis:
        st.info("Nenhum ativo elegível para análise contábil.")
        return

    st.subheader("🏢 Seleção de Ativo")
    current_ativo = st.session_state.get("fund_ativo_sel", ativos_elegiveis[0])
    default_ativo_idx = ativos_elegiveis.index(current_ativo) if current_ativo in ativos_elegiveis else 0

    ativo_sel = st.selectbox(
        "Escolha um Ativo da Carteira:",
        options=ativos_elegiveis,
        index=default_ativo_idx,
        key="fund_select_ativo"
    )
    st.session_state["fund_ativo_sel"] = ativo_sel

    tipo_ativo_sel = df_holdings[df_holdings["ticker"] == ativo_sel]["tipo"].iloc[0]
    is_fii = (tipo_ativo_sel == "FIIs" or "FII" in str(ativo_sel).upper())

    if not is_fii:
        st.subheader("📅 Periodicidade")
        periodos = ["Anual", "Trimestral"]
        current_periodo = st.session_state.get("fund_periodo_sel", "Anual")
        default_per_idx = periodos.index(current_periodo) if current_periodo in periodos else 0

        periodo_sel = st.radio(
            "Período dos Demonstrativos:",
            options=periodos,
            index=default_per_idx,
            horizontal=True,
            key="fund_radio_periodo"
        )
        st.session_state["fund_periodo_sel"] = periodo_sel

    st.markdown("---")
    st.subheader("🔄 Atualização de Dados")

    if st.button(f"🔄 Atualizar {ativo_sel}", use_container_width=True, type="primary"):
        with st.spinner(f"Buscando demonstrativos mais recentes de {ativo_sel} no Yahoo Finance..."):
            try:
                success = sync_fundamental_data_from_yfinance(ativo_sel)
                if success:
                    st.success(f"✅ Dados de {ativo_sel} atualizados!")
                    st.rerun()
                else:
                    st.error("❌ Falha ao atualizar dados.")
            except Exception as e:
                st.error(f"Erro: {e}")

    if st.button("📊 Sincronizar Todos os Ativos", use_container_width=True):
        with st.spinner("Buscando dados contábeis em lote no Yahoo Finance..."):
            try:
                res = sync_fundamental_data_from_yfinance()
                if res:
                    st.success("✅ Demonstrativos atualizados!")
                    st.rerun()
                else:
                    st.warning("⚠️ Nenhum ticker elegível.")
            except Exception as e:
                st.error(f"Erro: {e}")


def _render_sidebar_consultoria_ia():
    st.header("🤖 Consultoria IA")
    st.caption("Recomendações e diagnósticos de alocação via Google Gemini.")

    gemini_key = os.getenv("GEMINI_API_KEY", "")
    if gemini_key:
        st.success("🟢 Gemini API Ativa")
    else:
        st.warning("🟡 Gemini API Não Configurada")
        st.caption("Configure sua chave em `⚙️ Configurações` ou no `.env`.")

    st.markdown("---")
    st.info("💡 **Como a IA analisa:** O modelo Gemini 1.5 Flash combina a posição atual de custódia com seu histórico orçamentário para sugerir aportes inteligentes.")

def _render_sidebar_importar_gastos():
    st.header("📥 Importação")
    st.caption("Ingestão de dados e conciliação inteligente.")

    # Exibe badge de itens em staging se houver
    df_staging = st.session_state.get("df_staging_transactions", pd.DataFrame())
    qtd_staging = len(df_staging) if df_staging is not None else 0

    if qtd_staging > 0:
        st.warning(f"⚠️ **{qtd_staging} transação(ões)** aguardando conciliação.")
        if st.button("🗑️ Descartar Fila de Revisão", use_container_width=True):
            st.session_state.df_staging_transactions = pd.DataFrame()
            st.success("Fila de revisão limpa!")
            st.rerun()
    else:
        st.info("✨ Nenhuma transação pendente na fila.")

    st.markdown("---")
    st.subheader("📌 Métodos Suportados")
    st.markdown("- 📸 OCR de Prints e Comprovantes (IA)\n- 📄 Extratos Bancários (.OFX / .CSV)\n- 🏦 Open Finance (Pluggy)")

def _render_sidebar_editor_planilhas():
    st.header("📝 Editor de Planilhas")
    st.caption("Selecione a planilha e tabela para visualização e edição direta.")

    from src.services.data_loader import get_all_editable_spreadsheets, load_sheet_data
    spreadsheets_list = get_all_editable_spreadsheets()

    if not spreadsheets_list:
        st.warning("Nenhuma planilha configurada no `.env`.")
        return

    spreadsheet_titles = [s["title"] for s in spreadsheets_list]
    
    if "editor_selected_sheet" not in st.session_state or st.session_state.editor_selected_sheet not in spreadsheet_titles:
        st.session_state.editor_selected_sheet = spreadsheet_titles[0]

    def on_sheet_change():
        selected = st.session_state["sidebar_editor_sheet_select"]
        st.session_state.editor_selected_sheet = selected
        new_meta = next((s for s in spreadsheets_list if s["title"] == selected), spreadsheets_list[0])
        st.session_state.editor_selected_tab = new_meta["tabs"][0]
        # Limpa filtros ao trocar de planilha
        st.session_state["editor_filter_categories"] = []
        st.session_state["editor_filter_accounts"] = []
        st.session_state["editor_filter_month"] = "Todos"
        st.session_state["editor_filter_status"] = "Todos"

    current_idx = spreadsheet_titles.index(st.session_state.editor_selected_sheet)
    st.selectbox(
        "📁 Escolha a Planilha:",
        options=spreadsheet_titles,
        index=current_idx,
        key="sidebar_editor_sheet_select",
        on_change=on_sheet_change
    )

    active_meta = next((s for s in spreadsheets_list if s["title"] == st.session_state.editor_selected_sheet), spreadsheets_list[0])
    available_tabs = active_meta.get("tabs", ["Despesas"])

    if "editor_selected_tab" not in st.session_state or st.session_state.editor_selected_tab not in available_tabs:
        st.session_state.editor_selected_tab = available_tabs[0]

    def on_tab_change():
        st.session_state.editor_selected_tab = st.session_state["sidebar_editor_tab_radio"]
        # Limpa filtros ao trocar de aba
        st.session_state["editor_filter_categories"] = []
        st.session_state["editor_filter_accounts"] = []
        st.session_state["editor_filter_month"] = "Todos"
        st.session_state["editor_filter_status"] = "Todos"

    tab_idx = available_tabs.index(st.session_state.editor_selected_tab)
    st.radio(
        "📑 Escolha a Aba / Tabela:",
        options=available_tabs,
        index=tab_idx,
        key="sidebar_editor_tab_radio",
        on_change=on_tab_change
    )

    st.markdown("---")
    st.subheader("🔍 Filtros de Visualização")

    # Carrega dados para alimentar as opções dos filtros dinamicamente
    df_preview = load_sheet_data(active_meta["spreadsheet_id"], st.session_state.editor_selected_tab)

    # 1. Filtro de Texto (Nome / Descrição / Papel)
    busca_txt = st.text_input(
        "🔎 Buscar Registro:",
        value=st.session_state.get("editor_filter_search", ""),
        placeholder="Ex: Salário, Supermercado, ITUB3...",
        key="editor_input_search"
    )
    st.session_state["editor_filter_search"] = busca_txt

    # 2. Filtro de Categorias
    categorias_disponiveis = []
    if not df_preview.empty and "Categoria" in df_preview.columns:
        categorias_disponiveis = sorted([str(c).strip() for c in df_preview["Categoria"].dropna().unique() if str(c).strip()])
    
    if categorias_disponiveis:
        cat_sel = st.multiselect(
            "🏷️ Categorias:",
            options=categorias_disponiveis,
            default=st.session_state.get("editor_filter_categories", []),
            key="editor_filter_multiselect_cats"
        )
        st.session_state["editor_filter_categories"] = cat_sel

    # 3. Filtro de Contas (Débito / Crédito)
    contas_disponiveis = []
    label_conta = "Contas"
    if not df_preview.empty:
        if "Conta debitada" in df_preview.columns:
            label_conta = "Contas Debitadas"
            contas_disponiveis = sorted([str(c).strip() for c in df_preview["Conta debitada"].dropna().unique() if str(c).strip()])
        elif "Conta creditada" in df_preview.columns:
            label_conta = "Contas Creditadas"
            contas_disponiveis = sorted([str(c).strip() for c in df_preview["Conta creditada"].dropna().unique() if str(c).strip()])
            
    if contas_disponiveis:
        contas_sel = st.multiselect(
            f"🏦 {label_conta}:",
            options=contas_disponiveis,
            default=st.session_state.get("editor_filter_accounts", []),
            key="editor_filter_multiselect_accounts"
        )
        st.session_state["editor_filter_accounts"] = contas_sel

    # 4. Filtro de Mês/Ano (Competência)
    meses_disponiveis = ["Todos"]
    date_col = next((c for c in ["Gasto em", "Recebido em", "data envio", "Data"] if not df_preview.empty and c in df_preview.columns), None)
    if date_col and not df_preview.empty:
        dts = pd.to_datetime(df_preview[date_col], dayfirst=True, errors="coerce").dropna()
        if not dts.empty:
            m_list = sorted(dts.dt.strftime("%m/%Y").unique().tolist(), key=lambda x: pd.to_datetime(x, format="%m/%Y"), reverse=True)
            meses_disponiveis += m_list

    cur_mes = st.session_state.get("editor_filter_month", "Todos")
    if cur_mes not in meses_disponiveis:
        cur_mes = "Todos"
    mes_sel = st.selectbox(
        "🗓️ Mês/Ano (Competência):",
        options=meses_disponiveis,
        index=meses_disponiveis.index(cur_mes),
        key="editor_filter_selectbox_month"
    )
    st.session_state["editor_filter_month"] = mes_sel

    # 5. Filtro de Status (Dias até)
    if not df_preview.empty and "Dias até" in df_preview.columns:
        status_opcoes = ["Todos", "Já creditado / Já debitado", "A vencer (Futuro)", "Hoje", "Vencido / Atrasado"]
        cur_status = st.session_state.get("editor_filter_status", "Todos")
        if cur_status not in status_opcoes:
            cur_status = "Todos"
        status_sel = st.selectbox(
            "⏳ Status (Dias até):",
            options=status_opcoes,
            index=status_opcoes.index(cur_status),
            key="editor_filter_selectbox_status"
        )
        st.session_state["editor_filter_status"] = status_sel

    # 6. Ordenação da Tabela (Coluna e Direção)
    st.markdown("---")
    st.subheader("↕️ Ordenação da Tabela")

    colunas_ordenaveis = [c for c in df_preview.columns if c not in ["_orig_idx"]] if not df_preview.empty else []
    if colunas_ordenaveis:
        default_sort = next((c for c in ["Gasto em", "Recebido em", "data envio", "Data", "Valor"] if c in colunas_ordenaveis), colunas_ordenaveis[0])
        cur_sort = st.session_state.get("editor_sort_column", default_sort)
        if cur_sort not in colunas_ordenaveis:
            cur_sort = default_sort

        def on_sort_change():
            st.session_state.editor_sort_column = st.session_state["editor_sidebar_sort_col"]

        sort_col_sel = st.selectbox(
            "📌 Ordenar por:",
            options=colunas_ordenaveis,
            index=colunas_ordenaveis.index(cur_sort),
            key="editor_sidebar_sort_col",
            on_change=on_sort_change
        )
        st.session_state["editor_sort_column"] = sort_col_sel

        dir_opcoes = [
            "🔽 Decrescente (Z-A / Mais recente / Maior)",
            "🔼 Crescente (A-Z / Mais antigo / Menor)"
        ]
        cur_dir = st.session_state.get("editor_sort_direction", dir_opcoes[0])
        if cur_dir not in dir_opcoes:
            cur_dir = dir_opcoes[0]

        def on_dir_change():
            st.session_state.editor_sort_direction = st.session_state["editor_sidebar_sort_dir"]
            st.session_state.editor_sort_ascending = "Crescente" in st.session_state["editor_sidebar_sort_dir"]

        sort_dir_sel = st.radio(
            "Ordem:",
            options=dir_opcoes,
            index=dir_opcoes.index(cur_dir),
            key="editor_sidebar_sort_dir",
            on_change=on_dir_change
        )
        st.session_state["editor_sort_direction"] = sort_dir_sel
        st.session_state["editor_sort_ascending"] = "Crescente" in sort_dir_sel

    # Botão de Limpar Filtros
    has_active_filters = bool(
        st.session_state.get("editor_filter_search")
        or st.session_state.get("editor_filter_categories")
        or st.session_state.get("editor_filter_accounts")
        or st.session_state.get("editor_filter_month", "Todos") != "Todos"
        or st.session_state.get("editor_filter_status", "Todos") != "Todos"
    )

    if has_active_filters:
        if st.button("🧹 Limpar Todos os Filtros", use_container_width=True):
            st.session_state["editor_filter_search"] = ""
            st.session_state["editor_filter_categories"] = []
            st.session_state["editor_filter_accounts"] = []
            st.session_state["editor_filter_month"] = "Todos"
            st.session_state["editor_filter_status"] = "Todos"
            st.rerun()

    st.markdown("---")
    st.markdown(f"**Tipo:** `{active_meta.get('type', 'Geral').capitalize()}`")
    if active_meta.get("year"):
        st.markdown(f"**Ano Referência:** `{active_meta.get('year')}`")

    st.link_button("🔗 Abrir no Google Sheets", active_meta.get("url", "#"), use_container_width=True)

    st.markdown("---")
    last_sync = db_manager.get_last_sync_time()
    st.info(f"🕒 **Última sincronização:** {last_sync if last_sync else 'Nunca sincronizado'}")

def _render_sidebar_configuracoes():
    st.header("⚙️ Configurações")
    st.caption("Painel central de conexões, credenciais e integrações da aplicação.")
    st.markdown("---")
    st.markdown("Use esta página para alternar entre fontes de dados, atualizar chaves de API e testar a saúde da infraestrutura.")

def _render_sidebar_default():
    st.header("⚙️ Painel de Controle")
    st.caption("Paulo Investimentos Pessoais")
