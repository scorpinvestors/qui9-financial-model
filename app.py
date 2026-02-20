import streamlit as st
import pandas as pd
import numpy as np
import math
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(page_title="Qui9 - Hoja de Costos Viva", layout="wide")
st.title("📑 Estructura de Costos Consolidada (En Vivo)")
st.markdown("Simulador de producción con lógica de **Empaque Multinivel** y Rendimiento.")

st.page_link("pages/1_Unit_Economics.py", label="Ir a Unit Economics & Análisis de Lotes", icon="📊")
st.markdown("---")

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
        return None

# --- INICIALIZAR MEMORIA GLOBAL ---
if 'pres' not in st.session_state: st.session_state['pres'] = "80g"
if 'vol' not in st.session_state: st.session_state['vol'] = 1900
if 'merma' not in st.session_state: st.session_state['merma'] = 5.0
if 'exp' not in st.session_state: st.session_state['exp'] = 2.0
if 'ops' not in st.session_state: st.session_state['ops'] = 8
if 'cap' not in st.session_state: st.session_state['cap'] = 2.5
if 'jor' not in st.session_state: st.session_state['jor'] = 60.0
if 'tanda' not in st.session_state: st.session_state['tanda'] = 20.0
if 'ctanda' not in st.session_state: st.session_state['ctanda'] = 190.0
if 'vol_mes' not in st.session_state: st.session_state['vol_mes'] = 2500
if 'cac' not in st.session_state: st.session_state['cac'] = 5.0

# --- SIDEBAR: CONTROLES CON MEMORIA PERSISTENTE ---
with st.sidebar:
    if st.button("🔄 Sincronizar Sheets"):
        st.cache_data.clear()
        
    st.header("Parámetros del Lote")
    idx_pres = ["80g", "160g", "320g"].index(st.session_state['pres'])
    presentacion = st.selectbox("Presentación a costear", ["80g", "160g", "320g"], index=idx_pres)
    st.session_state['pres'] = presentacion
    
    volumen = st.number_input("Unidades a producir", min_value=1, step=100, value=st.session_state['vol'])
    st.session_state['vol'] = volumen
    
    st.markdown("---")
    st.header("Física y Rendimiento")
    merma_input = st.number_input("Merma de Quinua (%)", min_value=0.0, max_value=99.0, value=st.session_state['merma'])
    st.session_state['merma'] = merma_input
    merma_quinua = merma_input / 100
    
    expansion_quinua = st.number_input("Factor de Expansión Quinua (x)", min_value=0.1, value=st.session_state['exp'])
    st.session_state['exp'] = expansion_quinua
    
    st.markdown("---")
    st.header("Mano de Obra Directa")
    num_operarios = st.number_input("Número de Operarios", min_value=1, step=1, value=st.session_state['ops'])
    st.session_state['ops'] = num_operarios
    
    capacidad_mo_kg = st.number_input("Capacidad por Operario (kg CRUDOS/día)", min_value=0.1, value=st.session_state['cap'])
    st.session_state['cap'] = capacidad_mo_kg
    
    jornal_mo = st.number_input("Costo Jornal/Día (S/.)", min_value=0.0, value=st.session_state['jor'])
    st.session_state['jor'] = jornal_mo

    st.markdown("---")
    st.header("Logística y Gestión (CITE)")
    capacidad_tanda_kg = st.number_input("Tamaño de Tanda CITE (kg crudos)", min_value=0.1, value=st.session_state['tanda'])
    st.session_state['tanda'] = capacidad_tanda_kg
    
    costo_por_tanda = st.number_input("Costo Movilidad/Gestión por Tanda (S/.)", min_value=0.0, value=st.session_state['ctanda'])
    st.session_state['ctanda'] = costo_por_tanda

    st.markdown("---")
    st.header("Unit Economics (Mensual)")
    volumen_mensual = st.number_input("Volumen Ventas Mensual (Unds)", min_value=1, step=500, value=st.session_state['vol_mes'])
    st.session_state['vol_mes'] = volumen_mensual
    
    cac_estimado = st.number_input("Costo Adquisición Cliente (CAC) S/.", min_value=0.01, step=1.0, value=st.session_state['cac'])
    st.session_state['cac'] = cac_estimado

# --- LECTURA Y LÓGICA DE DATOS ---
df_var_raw = cargar_datos(url_var)
df_fijos_raw = cargar_datos(url_fijos)

if df_var_raw is not None and df_fijos_raw is not None:
    rendimiento_real = (1 - merma_quinua) * expansion_quinua 
    
    gramos_por_envase = int(presentacion.replace('g', ''))
    kg_finales_producir = (volumen * gramos_por_envase) / 1000 
    kg_crudos_necesarios = kg_finales_producir / rendimiento_real 
    
    # 1. Mano de Obra
    capacidad_equipo_diaria = capacidad_mo_kg * num_operarios
    dias_necesarios = kg_crudos_necesarios / capacidad_equipo_diaria
    costo_mo_total = dias_necesarios * num_operarios * jornal_mo

    # 2. Logística (Tandas)
    tandas_necesarias = math.ceil(kg_crudos_necesarios / capacidad_tanda_kg)
    costo_movilidad_total = tandas_necesarias * costo_por_tanda

    # 3. Procesar Insumos con Lógica Multinivel
    mult_interior = 1
    if presentacion == '160g': mult_interior = 2
    elif presentacion == '320g': mult_interior = 4

    lista_variables = []
    for _, row in df_var_raw.iterrows():
        item = str(row.iloc[0]).lower()
        if any(k in item for k in ['mano de obra', 'movilidad', 'gestión', 'gestion']): continue
        
        cant_compra = pd.to_numeric(row['Cantidad Compra'], errors='coerce') or 0
        precio_compra = pd.to_numeric(row['Precio Compra (S/)'], errors='coerce') or 0
        uso_unitario = pd.to_numeric(row[f'Uso {presentacion}'], errors='coerce') or 0
        
        if cant_compra == 0: continue
        
        costo_total_item = 0
        
        if 'cite' in item:
            costo_total_item = (precio_compra / cant_compra) * (kg_crudos_necesarios * 1000)
        elif 'envase interior' in item:
            costo_total_item = (precio_compra / cant_compra) * mult_interior * volumen
        elif 'envase ext' in item:
            if presentacion in item: # Solo si el envase exterior es para este gramaje
                costo_total_item = (precio_compra / cant_compra) * uso_unitario * volumen
        else:
            rend_insumo = rendimiento_real if 'quinua' in item else 1.0
            costo_total_item = (precio_compra / (cant_compra * rend_insumo)) * uso_unitario * volumen
            
        if costo_total_item > 0:
            lista_variables.append({"Item": row.iloc[0], "Costo Fijo (S/.)": np.nan, "Costo Variable (S/.)": costo_total_item})

    df_var = pd.DataFrame(lista_variables)

    # Agregar MO y Movilidad
    fila_op = pd.DataFrame([
        {"Item": f"Mano de Obra Directa ({num_operarios} operarios)", "Costo Fijo (S/.)": np.nan, "Costo Variable (S/.)": costo_mo_total},
        {"Item": "Movilidad/Gestión Operativa (Tandas)", "Costo Fijo (S/.)": np.nan, "Costo Variable (S/.)": costo_movilidad_total}
    ])
    df_var = pd.concat([df_var, fila_op], ignore_index=True)

    # 4. Costos Fijos
    df_fijos_raw.iloc[:, 1] = pd.to_numeric(df_fijos_raw.iloc[:, 1], errors='coerce').fillna(0)
    df_fijos = pd.DataFrame({
        "Item": df_fijos_raw.iloc[:, 0],
        "Costo Fijo (S/.)": df_fijos_raw.iloc[:, 1],
        "Costo Variable (S/.)": np.nan
    })
    # Filtrar movilidad de fijos para evitar duplicados
    df_fijos = df_fijos[~df_fijos['Item'].str.contains('movilidad', case=False, na=False)]

    # 5. Consolidado
    df_final = pd.concat([df_var, df_fijos], ignore_index=True)
    total_fijo = df_final['Costo Fijo (S/.)'].sum()
    total_var = df_final['Costo Variable (S/.)'].sum()
    
    fila_total = pd.DataFrame([{"Item": "TOTAL", "Costo Fijo (S/.)": total_fijo, "Costo Variable (S/.)": total_var}])
    df_display = pd.concat([df_final, fila_total], ignore_index=True)

    # --- VISUALIZACIÓN ---
    def f_sol(x): 
        if pd.isna(x) or x == 0: return ""
        return f"S/. {x:,.2f}"

    st.subheader(f"Lote de {volumen:,.0f} unds. de {presentacion}")
    st.info(f"💡 **Logística:** Se procesan **{kg_crudos_necesarios:.2f} kg crudos** ({tandas_necesarias} tandas CITE). Tiempo de planta: **{dias_necesarios:.2f} días**.")
    
    st.dataframe(
        df_display.style
        .format({"Costo Fijo (S/.)": f_sol, "Costo Variable (S/.)": f_sol})
        .apply(lambda x: ['background-color: #f0f2f6; font-weight: bold' if x.name == df_display.index[-1] else '' for i in x], axis=1),
        use_container_width=True, hide_index=True
    )
    
    c1, c2, c3 = st.columns(3)
    c1.metric("Total OPEX (Fijos)", f"S/. {total_fijo:,.2f}")
    c2.metric("Total COGS (Variables)", f"S/. {total_var:,.2f}")
    c3.metric("Costo Total del Lote", f"S/. {total_fijo + total_var:,.2f}")

    # --- GRÁFICOS ---
    st.markdown("---")
    st.header("📊 Análisis Gráfico")
    df_graf = df_final.fillna(0)
    df_graf['Total'] = df_graf['Costo Fijo (S/.)'] + df_graf['Costo Variable (S/.)']
    
    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(px.pie(df_graf[df_graf['Costo Variable (S/.)']>0], values='Costo Variable (S/.)', names='Item', title="Variables", hole=0.4), use_container_width=True)
    with col2:
        st.plotly_chart(px.pie(df_graf[df_graf['Costo Fijo (S/.)']>0], values='Costo Fijo (S/.)', names='Item', title="Fijos", hole=0.4), use_container_width=True)
        
    st.subheader("Pareto de Costos Totales")
    df_p = df_graf.sort_values('Total', ascending=False)
    df_p['Acc'] = (df_p['Total'] / df_p['Total'].sum()).cumsum() * 100
    fig_p = go.Figure()
    fig_p.add_trace(go.Bar(x=df_p['Item'], y=df_p['Total'], name="Costo S/."))
    fig_p.add_trace(go.Scatter(x=df_p['Item'], y=df_p['Acc'], name="% Acumulado", yaxis="y2"))
    fig_p.update_layout(yaxis2=dict(overlaying="y", side="right", range=[0, 105]), hovermode="x unified")
    st.plotly_chart(fig_p, use_container_width=True)

else:
    st.warning("Cargando datos...")