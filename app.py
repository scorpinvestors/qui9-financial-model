import streamlit as st
import pandas as pd
import numpy as np
import math
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(page_title="Qui9 - Hoja de Costos Viva", layout="wide")
st.title("📑 Estructura de Costos Consolidada (En Vivo)")
st.markdown("Modelo con Inteligencia de Planta, Logística y Análisis Gráfico.")

# --- ENLACES DE GOOGLE SHEETS ---
url_var = "https://docs.google.com/spreadsheets/d/e/2PACX-1vSPFaVf_Inp2u2lu-qcJBKeurO2EkxNFhMXkjErHi-FqwCIOkwb8lMPaCYMCqWtnnncYgi0GmQLPbom/pub?gid=466339535&single=true&output=csv"
url_fijos = "https://docs.google.com/spreadsheets/d/e/2PACX-1vSPFaVf_Inp2u2lu-qcJBKeurO2EkxNFhMXkjErHi-FqwCIOkwb8lMPaCYMCqWtnnncYgi0GmQLPbom/pub?gid=1993110186&single=true&output=csv"

@st.cache_data(ttl=15)
def cargar_datos(url):
    try:
        df = pd.read_csv(url)
        df.columns = df.columns.str.strip()
        return df
    except Exception as e:
        st.error(f"Error leyendo el enlace. Detalle: {e}")
        return None

# --- SIDEBAR: CONTROLES OPERATIVOS ---
with st.sidebar:
    if st.button("🔄 Sincronizar Sheets"):
        st.cache_data.clear()
        
    st.header("Parámetros del Lote")
    presentacion = st.selectbox("Presentación a costear", ["80g", "160g", "320g"])
    volumen = st.number_input("Unidades a producir", value=1000, step=100)
    
    st.markdown("---")
    st.header("Física y Rendimiento")
    merma_quinua = st.number_input("Merma de Quinua (%)", value=5.0) / 100
    expansion_quinua = st.number_input("Factor de Expansión Quinua (x)", value=2.0)
    
    st.markdown("---")
    st.header("Mano de Obra Directa")
    num_operarios = st.number_input("Número de Operarios", min_value=1, value=8, step=1)
    capacidad_mo_kg = st.number_input("Capacidad por Operario (kg CRUDOS/día)", value=2.5)
    jornal_mo = st.number_input("Costo Jornal/Día (S/.)", value=60.0)

    st.markdown("---")
    st.header("Logística y Gestión (CITE)")
    capacidad_tanda_kg = st.number_input("Tamaño de Tanda CITE (kg crudos)", value=20.0)
    costo_por_tanda = st.number_input("Costo Movilidad/Gestión por Tanda (S/.)", value=190.0)

# --- LECTURA DE DATOS ---
df_var_raw = cargar_datos(url_var)
df_fijos_raw = cargar_datos(url_fijos)

if df_var_raw is not None and df_fijos_raw is not None:
    
    # --- 1. LÓGICA DE RENDIMIENTO GLOBAL ---
    rendimiento_real = (1 - merma_quinua) * expansion_quinua 
    
    gramos_por_envase = int(presentacion.replace('g', ''))
    kg_finales_producir = (volumen * gramos_por_envase) / 1000 
    kg_crudos_necesarios = kg_finales_producir / rendimiento_real 
    
    # --- 2. LÓGICA DE MANO DE OBRA (EN EQUIPO) ---
    capacidad_equipo_diaria = capacidad_mo_kg * num_operarios
    dias_necesarios = kg_crudos_necesarios / capacidad_equipo_diaria
    costo_mo_total = dias_necesarios * num_operarios * jornal_mo
    df_var_raw = df_var_raw[~df_var_raw.iloc[:, 0].str.contains('mano de obra', case=False, na=False)]

    # --- 3. LÓGICA DE LOGÍSTICA (TANDAS) ---
    tandas_necesarias = math.ceil(kg_crudos_necesarios / capacidad_tanda_kg)
    costo_movilidad_total = tandas_necesarias * costo_por_tanda
    df_var_raw = df_var_raw[~df_var_raw.iloc[:, 0].str.contains('movilidad', case=False, na=False)]
    df_fijos_raw = df_fijos_raw[~df_fijos_raw.iloc[:, 0].str.contains('movilidad', case=False, na=False)]

    # --- 4. PROCESAR INSUMOS VARIABLES RESTANTES ---
    df_var = pd.DataFrame()
    df_var['Item'] = df_var_raw.iloc[:, 0]
    
    cols_num = ['Cantidad Compra', 'Precio Compra (S/)', f'Uso {presentacion}']
    for col in cols_num:
        if col in df_var_raw.columns:
            df_var_raw[col] = pd.to_numeric(df_var_raw[col], errors='coerce').fillna(0)
            
    df_var_raw['Rendimiento_Insumo'] = 1.0
    es_quinua = df_var_raw.iloc[:, 0].str.contains('quinua', case=False, na=False)
    df_var_raw.loc[es_quinua, 'Rendimiento_Insumo'] = rendimiento_real
        
    costo_base = np.where(df_var_raw['Cantidad Compra'] != 0, 
                          df_var_raw['Precio Compra (S/)'] / (df_var_raw['Cantidad Compra'] * df_var_raw['Rendimiento_Insumo']), 0)
    
    df_var['Costo Fijo (S/.)'] = np.nan
    df_var['Costo Variable (S/.)'] = costo_base * df_var_raw[f'Uso {presentacion}'] * volumen

    # ✨ CORRECCIÓN CITE: Calcular sobre materia prima inicial (crudos)
    es_cite = df_var['Item'].str.contains('cite', case=False, na=False)
    if es_cite.any():
        precio_cite = df_var_raw.loc[es_cite, 'Precio Compra (S/)'].values[0]
        cantidad_cite = df_var_raw.loc[es_cite, 'Cantidad Compra'].values[0]
        costo_cite_por_gr_crudo = precio_cite / cantidad_cite
        # Reemplazamos el cálculo: gramos crudos necesarios * costo por gramo
        df_var.loc[es_cite, 'Costo Variable (S/.)'] = (kg_crudos_necesarios * 1000) * costo_cite_por_gr_crudo

    # Insertar filas operativas calculadas
    fila_op = pd.DataFrame([
        {"Item": f"Mano de Obra Directa ({num_operarios} operarios)", "Costo Fijo (S/.)": np.nan, "Costo Variable (S/.)": costo_mo_total},
        {"Item": "Movilidad/Gestión Operativa", "Costo Fijo (S/.)": np.nan, "Costo Variable (S/.)": costo_movilidad_total}
    ])
    df_var = pd.concat([df_var, fila_op], ignore_index=True)

    # --- 5. PROCESAR COSTOS FIJOS ---
    df_fijos = pd.DataFrame()
    df_fijos['Item'] = df_fijos_raw.iloc[:, 0]
    monto_fijo = pd.to_numeric(df_fijos_raw.iloc[:, 1], errors='coerce').fillna(0) 
    df_fijos['Costo Fijo (S/.)'] = monto_fijo
    df_fijos['Costo Variable (S/.)'] = np.nan

    # --- 6. ENSAMBLAR Y SUMAR ---
    df_consolidado = pd.concat([df_var, df_fijos], ignore_index=True)
    df_consolidado = df_consolidado[(df_consolidado['Costo Fijo (S/.)'] > 0) | (df_consolidado['Costo Variable (S/.)'] > 0)]

    total_fijo = df_consolidado['Costo Fijo (S/.)'].sum()
    total_var = df_consolidado['Costo Variable (S/.)'].sum()
    
    fila_total = pd.DataFrame([{"Item": "TOTAL", "Costo Fijo (S/.)": total_fijo, "Costo Variable (S/.)": total_var}])
    df_final = pd.concat([df_consolidado, fila_total], ignore_index=True)

    # --- VISUALIZACIÓN TABLA ---
    def format_currency(val):
        if pd.isna(val) or val == 0: return ""
        return f"S/. {val:,.2f}"

    st.subheader(f"Lote de {volumen:,.0f} unds. de {presentacion}")
    st.info(f"💡 **Logística:** Se procesan **{kg_crudos_necesarios:.1f} kg crudos** ({tandas_necesarias} tandas CITE). Tiempo de planta: **{dias_necesarios:.1f} días**.")
    
    st.dataframe(
        df_final.style
        .format({"Costo Fijo (S/.)": format_currency, "Costo Variable (S/.)": format_currency})
        .apply(lambda x: ['background-color: #f0f2f6; font-weight: bold' if x.name == df_final.index[-1] else '' for i in x], axis=1),
        use_container_width=True, hide_index=True
    )
    
    c1, c2, c3 = st.columns(3)
    c1.metric("Total OPEX (Fijos)", f"S/. {total_fijo:,.2f}")
    c2.metric("Total COGS (Variables)", f"S/. {total_var:,.2f}")
    c3.metric("Costo Total del Lote", f"S/. {total_fijo + total_var:,.2f}")

    st.markdown("---")
    
    # --- 7. VISUALIZACIÓN GRÁFICA (TORTAS Y PARETO) ---
    st.header("📊 Análisis Gráfico de Costos")
    
    # Data para gráficos (Sin la fila TOTAL)
    df_graficos = df_consolidado.copy()
    df_graficos['Costo Fijo (S/.)'] = df_graficos['Costo Fijo (S/.)'].fillna(0)
    df_graficos['Costo Variable (S/.)'] = df_graficos['Costo Variable (S/.)'].fillna(0)
    df_graficos['Costo Total'] = df_graficos['Costo Fijo (S/.)'] + df_graficos['Costo Variable (S/.)']
    
    # GRÁFICOS DE TORTA (PIE CHARTS)
    col_pie1, col_pie2 = st.columns(2)
    with col_pie1:
        st.subheader("Distribución: Costos Variables")
        df_pie_var = df_graficos[df_graficos['Costo Variable (S/.)'] > 0]
        fig_var = px.pie(df_pie_var, values='Costo Variable (S/.)', names='Item', hole=0.4)
        fig_var.update_traces(textposition='inside', textinfo='percent+label')
        st.plotly_chart(fig_var, use_container_width=True)
        
    with col_pie2:
        st.subheader("Distribución: Costos Fijos (OPEX)")
        df_pie_fij = df_graficos[df_graficos['Costo Fijo (S/.)'] > 0]
        fig_fij = px.pie(df_pie_fij, values='Costo Fijo (S/.)', names='Item', hole=0.4)
        fig_fij.update_traces(textposition='inside', textinfo='percent+label')
        st.plotly_chart(fig_fij, use_container_width=True)

    # GRÁFICO DE PARETO (80/20 Rule)
    st.subheader("Gráfico de Pareto (Todos los Costos)")
    st.markdown("Identifica cuáles insumos o gastos representan el 80% del egreso de caja en este lote.")
    
    # Preparamos data para Pareto
    df_pareto = df_graficos.sort_values(by='Costo Total', ascending=False).reset_index(drop=True)
    df_pareto['Porcentaje'] = (df_pareto['Costo Total'] / df_pareto['Costo Total'].sum()) * 100
    df_pareto['Acumulado (%)'] = df_pareto['Porcentaje'].cumsum()
    
    # Construcción del Pareto con Plotly Graph Objects (Doble Eje)
    fig_pareto = go.Figure()
    # Barras de Costos
    fig_pareto.add_trace(go.Bar(
        x=df_pareto['Item'], y=df_pareto['Costo Total'],
        name="Costo en S/.", marker_color='#3b82f6'
    ))
    # Línea de Porcentaje Acumulado
    fig_pareto.add_trace(go.Scatter(
        x=df_pareto['Item'], y=df_pareto['Acumulado (%)'],
        name="% Acumulado", mode="lines+markers", marker_color='#ef4444',
        yaxis="y2"
    ))
    
    # Configuración de los ejes
    fig_pareto.update_layout(
        yaxis=dict(title="Monto (S/.)"),
        yaxis2=dict(title="Porcentaje Acumulado (%)", overlaying="y", side="right", range=[0, 105]),
        legend=dict(x=0.8, y=0.1),
        hovermode="x unified"
    )
    
    st.plotly_chart(fig_pareto, use_container_width=True)

else:
    st.warning("Cargando datos...")