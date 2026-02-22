import streamlit as st
import pandas as pd
import numpy as np
import math
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(page_title="Qui9 - Planeamiento Financiero", layout="wide")
st.title("📊 Planeamiento Financiero y Evaluación: Qui9")
st.page_link("app.py", label="⬅️ Volver al Simulador", icon="🔙")
st.markdown("---")

# --- 1. INICIALIZACIÓN DE SESSION STATE (MEMORIA) ---
if 'vol_mes' not in st.session_state: st.session_state['vol_mes'] = 368
if 'capex' not in st.session_state: st.session_state['capex'] = 5000.0
if 'dso' not in st.session_state: st.session_state['dso'] = 60
if 'wacc_val' not in st.session_state: st.session_state['wacc_val'] = 15.0

# --- ENLACES Y CARGA ---
url_var = "https://docs.google.com/spreadsheets/d/e/2PACX-1vSPFaVf_Inp2u2lu-qcJBKeurO2EkxNFhMXkjErHi-FqwCIOkwb8lMPaCYMCqWtnnncYgi0GmQLPbom/pub?gid=466339535&single=true&output=csv"
url_fijos = "https://docs.google.com/spreadsheets/d/e/2PACX-1vSPFaVf_Inp2u2lu-qcJBKeurO2EkxNFhMXkjErHi-FqwCIOkwb8lMPaCYMCqWtnnncYgi0GmQLPbom/pub?gid=1993110186&single=true&output=csv"

@st.cache_data(ttl=15)
def cargar_datos(url):
    try:
        df = pd.read_csv(url)
        df.columns = df.columns.str.strip()
        return df
    except: return None

# --- 2. SIDEBAR: CUADRO DE SUPUESTOS ---
with st.sidebar:
    st.header("📋 Parámetros de Simulación")
    
    with st.expander("📈 1. Ventas y Crecimiento", expanded=False):
        vol_inicial = st.number_input("Ventas Totales Mes 1 (Unds)", min_value=1, value=st.session_state['vol_mes'])
        st.session_state['vol_mes'] = vol_inicial
        tasa_crec_mensual = st.slider("Crecimiento Mensual (%)", 0.0, 50.0, 20.0) / 100
        tasa_crec_anual = st.slider("Crecimiento Anual (Años 2-5) %", 10.0, 150.0, 20.0) / 100
    
    with st.expander("📦 2. Mix de Productos", expanded=False):
        m80 = st.slider("% Mix 80g", 0, 100, 50)
        m160 = st.slider("% Mix 160g", 0, 100 - m80, 30)
        m320 = 100 - m80 - m160 
        st.info(f"Mix: 80g: {m80}% | 160g: {m160}% | 320g: {m320}%")
    
    with st.expander("🏪 3. Estrategia de Canales", expanded=False):
        mix_b2c = st.slider("% Venta Directa (B2C)", 0, 100, 70) / 100
        mix_b2b = 1.0 - mix_b2c

    with st.expander("💰 4. Matriz de Precios (Netos)", expanded=False):
        c1, c2 = st.columns(2)
        with c1:
            st.caption("B2C")
            p80_s = st.number_input("80g ", value=5.08, key="p80s")
            p160_s = st.number_input("160g ", value=9.31, key="p160s")
            p320_s = st.number_input("320g ", value=16.94, key="p320s")
        with c2:
            st.caption("B2B")
            p80_r = st.number_input("80g B2B", value=3.86, key="p80r")
            p160_r = st.number_input("160g B2B", value=7.30, key="p160r")
            p320_r = st.number_input("320g B2B", value=14.20, key="p320r")

    with st.expander("🛠️ 5. Inversión y Evaluación", expanded=True):
        capex = st.number_input("Inversión Maquinaria (CAPEX)", min_value=0.0, value=st.session_state['capex'], step=500.0)
        st.session_state['capex'] = capex
        c_inicial = st.number_input("Capital Inicial (Semilla)", value=15000)
        dso_b2b = st.select_slider("Días Cobranza B2B (DSO)", options=[0, 30, 60, 90], value=st.session_state['dso'])
        st.session_state['dso'] = dso_b2b
        wacc = st.slider("Tasa Descuento (WACC %)", 5.0, 40.0, st.session_state['wacc_val']) / 100
        st.session_state['wacc_val'] = wacc * 100
        t_renta = st.number_input("Impuesto Renta (%)", value=29.5) / 100

# --- 3. LÓGICA DE CÁLCULO ---
df_var = cargar_datos(url_var)
df_fijos = cargar_datos(url_fijos)

if df_var is not None and df_fijos is not None:
    fijos_mes = pd.to_numeric(df_fijos.iloc[:, 1], errors='coerce').fillna(0).sum()
    cv = {'80': 2.30, '160': 4.50, '320': 8.20} 
    cv_pond = (m80/100 * cv['80']) + (m160/100 * cv['160']) + (m320/100 * cv['320'])

    p_b2c = (m80/100 * p80_s) + (m160/100 * p160_s) + (m320/100 * p320_s)
    p_b2b = (m80/100 * p80_r) + (m160/100 * p160_r) + (m320/100 * p320_r)
    p_final = (p_b2c * mix_b2c) + (p_b2b * mix_b2b)

    # 1. Proyección 12 Meses
    data_12m = []
    u_act, caja_acc = vol_inicial, c_inicial - capex
    ventas_b2b_hist = [0.0] * 12
    lag_meses = dso_b2b // 30

    for m in range(1, 13):
        v_d, v_dist = u_act * mix_b2c * p_b2c, u_act * mix_b2b * p_b2b
        ventas_pnl = v_d + v_dist
        ventas_b2b_hist[m-1] = v_dist
        cobro = v_d + (ventas_b2b_hist[m-1-lag_meses] if m > lag_meses else 0)
        cogs, eb = u_act * cv_pond, ventas_pnl - (u_act * cv_pond) - fijos_mes
        un = eb - max(0, eb * t_renta)
        caja_acc += (cobro - (cogs + fijos_mes))
        
        data_12m.append({
            "Mes": m, "Ventas P&L": ventas_pnl, "Recaudación": cobro, 
            "COGS": cogs, "Fijos": fijos_mes, "EBITDA": eb, 
            "U. Neta": un, "Caja": caja_acc
        })
        u_act *= (1 + tasa_crec_mensual)
    df_12m = pd.DataFrame(data_12m)

    # 2. Proyección 5 Años
    data_5y = [{"Año": 1, "Unidades": df_12m['Ventas P&L'].sum()/p_final, "Ventas": df_12m['Ventas P&L'].sum(), "EBITDA": df_12m['EBITDA'].sum(), "U. Neta": df_12m['U. Neta'].sum()}]
    for i in range(2, 6):
        prev = data_5y[-1]
        ua = prev['Unidades'] * (1 + tasa_crec_anual)
        va = ua * p_final
        ea = (va - (ua * cv_pond)) - (fijos_mes * 12 * (1.10**(i-1)))
        un = ea - max(0, ea * t_renta)
        data_5y.append({"Año": i, "Unidades": ua, "Ventas": va, "EBITDA": ea, "U. Neta": un})
    df_5y = pd.DataFrame(data_5y)

    # --- 4. CÁLCULO VAN Y TIR (MOTOR REPARADO) ---
    inv_inicial = capex + c_inicial
    flujos = [-inv_inicial] + df_5y['U. Neta'].tolist()
    van = sum([f / (1 + wacc)**t for t, f in enumerate(flujos)])
    
    # NUEVO MOTOR TIR: Resuelve la ecuación polinomial de NPV=0
    def calcular_tir_robusta(cash_flows):
        try:
            # Los coeficientes de np.roots van de mayor grado a menor grado
            # NPV = C0 + C1*x + C2*x^2 ... donde x = 1/(1+r)
            coeffs = cash_flows[::-1] 
            roots = np.roots(coeffs)
            # Buscamos la raíz real positiva más lógica
            real_roots = roots[np.isreal(roots)].real
            possible_roots = real_roots[real_roots > 0]
            if len(possible_roots) > 0:
                return (1 / possible_roots[0] - 1) * 100
            return 0
        except: return 0
    
    tir_final = calcular_tir_robusta(flujos)

    # --- 5. RENDERIZADO VISUAL ---
    st.header("📈 Evaluación Financiera y Proyecciones")
    
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("VAN (NPV)", f"S/. {van:,.2f}", help="Valor Actual Neto")
    m2.metric("TIR (IRR)", f"{tir_final:.2f}%", help="Tasa Interna de Retorno")
    m3.metric("Ventas Año 1", f"S/. {df_12m['Ventas P&L'].sum():,.2f}")
    m4.metric("Caja Final Año 1", f"S/. {caja_acc:,.2f}", delta=f"{caja_acc - c_inicial:,.2f}")

    

    # Gráfico 1: EBITDA y Caja
    st.subheader("💧 Flujo de Efectivo y EBITDA Mensual")
    fig_ebitda_caja = go.Figure()
    fig_ebitda_caja.add_trace(go.Bar(x=df_12m['Mes'], y=df_12m['EBITDA'], name="EBITDA", marker_color='#3b82f6'))
    fig_ebitda_caja.add_trace(go.Scatter(x=df_12m['Mes'], y=df_12m['Caja'], name="Caja Acumulada", line=dict(color='#22c55e', width=3)))
    st.plotly_chart(fig_ebitda_caja, use_container_width=True)

    # Gráfico 2: Cascada
    st.subheader("🔍 Descomposición de Ingresos (Año 1 Acumulado)")
    v_t, eb_t, f_t = df_12m['Ventas P&L'].sum(), df_12m['EBITDA'].sum(), df_12m['Fijos'].sum()
    c_t = v_t - eb_t - f_t 
    
    fig_w = go.Figure(go.Waterfall(
        orientation="v", measure=["relative", "relative", "relative", "total"],
        x=["Ventas P&L", "COGS", "Gastos Fijos", "EBITDA Final"],
        text=[f"S/. {v_t:,.0f}", f"-{c_t:,.0f}", f"-{f_t:,.0f}", f"S/. {eb_t:,.0f}"],
        y=[v_t, -c_t, -f_t, eb_t],
        connector={"line":{"color":"rgb(63, 63, 63)"}},
    ))
    st.plotly_chart(fig_w, use_container_width=True)

    # Gráfico 3: Liquidez
    st.subheader("🏦 Dinámica de Liquidez (Venta vs Cobranza)")
    fig_liq = go.Figure()
    fig_liq.add_trace(go.Scatter(x=df_12m['Mes'], y=df_12m['Ventas P&L'], name="Venta (P&L)", line=dict(dash='dash', color='gray')))
    fig_liq.add_trace(go.Scatter(x=df_12m['Mes'], y=df_12m['Recaudación'], name="Recaudación Efectiva", fill='tozeroy', line=dict(color='#3b82f6', width=4)))
    st.plotly_chart(fig_liq, use_container_width=True)

    st.subheader("📄 P&L y Flujo de Caja (12 Meses)")
    st.dataframe(df_12m.style.format({
        "Ventas P&L": "S/. {:,.2f}", "Recaudación": "S/. {:,.2f}", 
        "COGS": "S/. {:,.2f}", "Fijos": "S/. {:,.2f}",
        "EBITDA": "S/. {:,.2f}", "Caja": "S/. {:,.2f}", "U. Neta": "S/. {:,.2f}"
    }), use_container_width=True, hide_index=True)

    # Sección 5 Años
    st.markdown("---")
    st.header("📊 Escalabilidad Quinquenal (5 Años)")
    st.dataframe(df_5y.style.format({
        "Unidades": "{:,.2f}", "Ventas": "S/. {:,.2f}", 
        "EBITDA": "S/. {:,.2f}", "U. Neta": "S/. {:,.2f}"
    }), use_container_width=True, hide_index=True)
    
    fig_5y = px.bar(df_5y, x="Año", y=["Ventas", "EBITDA", "U. Neta"], barmode='group',
                     title="Ventas vs EBITDA vs Utilidad Neta",
                     color_discrete_map={"Ventas": "#3b82f6", "EBITDA": "#fbbf24", "U. Neta": "#22c55e"})
    st.plotly_chart(fig_5y, use_container_width=True)

    st.markdown("---")
    st.header("💎 Valorización de Salida")
    multiplo = st.slider("Múltiplo EBITDA para Exit", 3, 12, 6)
    v_terminal = df_5y.iloc[-1]['EBITDA'] * multiplo
    st.success(f"Valorización Estimada al Año 5: **S/. {v_terminal:,.2f}**")

else:
    st.warning("Conectando con la base de datos operativa...")