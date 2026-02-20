import streamlit as st
import pandas as pd
import numpy as np
import math
import plotly.express as px

st.set_page_config(page_title="Qui9 - Unit Economics", layout="wide")
st.title("📈 Unit Economics & Análisis para Inversores")
st.page_link("app.py", label="⬅️ Volver al Simulador de Lotes", icon="🔙")
st.markdown("---")

url_var = "https://docs.google.com/spreadsheets/d/e/2PACX-1vSPFaVf_Inp2u2lu-qcJBKeurO2EkxNFhMXkjErHi-FqwCIOkwb8lMPaCYMCqWtnnncYgi0GmQLPbom/pub?gid=466339535&single=true&output=csv"
url_fijos = "https://docs.google.com/spreadsheets/d/e/2PACX-1vSPFaVf_Inp2u2lu-qcJBKeurO2EkxNFhMXkjErHi-FqwCIOkwb8lMPaCYMCqWtnnncYgi0GmQLPbom/pub?gid=1993110186&single=true&output=csv"

@st.cache_data(ttl=15)
def cargar_datos(url):
    try:
        df = pd.read_csv(url)
        df.columns = df.columns.str.strip()
        return df
    except:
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

# --- SIDEBAR: CONTROLES ---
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
    expansion_quinua = st.number_input("Factor de Expansión (x)", min_value=0.1, value=st.session_state['exp'])
    st.session_state['exp'] = expansion_quinua
    st.markdown("---")
    st.header("Mano de Obra Directa")
    num_operarios = st.number_input("Número de Operarios", min_value=1, value=st.session_state['ops'])
    st.session_state['ops'] = num_operarios
    capacidad_mo_kg = st.number_input("Capacidad Operario (kg crudo/día)", min_value=0.1, value=st.session_state['cap'])
    st.session_state['cap'] = capacidad_mo_kg
    jornal_mo = st.number_input("Jornal (S/.)", min_value=0.0, value=st.session_state['jor'])
    st.session_state['jor'] = jornal_mo
    st.markdown("---")
    st.header("Logística y CITE")
    capacidad_tanda_kg = st.number_input("Tanda CITE (kg crudos)", min_value=0.1, value=st.session_state['tanda'])
    st.session_state['tanda'] = capacidad_tanda_kg
    costo_por_tanda = st.number_input("Costo Movilidad/Tanda (S/.)", min_value=0.0, value=st.session_state['ctanda'])
    st.session_state['ctanda'] = costo_por_tanda
    st.markdown("---")
    st.header("Unit Economics (Mensual)")
    volumen_mensual = st.number_input("Volumen Ventas (Unds)", min_value=1, value=st.session_state['vol_mes'])
    st.session_state['vol_mes'] = volumen_mensual
    cac_estimado = st.number_input("CAC Estimado S/.", min_value=0.01, value=st.session_state['cac'])
    st.session_state['cac'] = cac_estimado

# --- LÓGICA DE CÁLCULO MEJORADA ---
df_var_raw = cargar_datos(url_var)
df_fijos_raw = cargar_datos(url_fijos)

if df_var_raw is not None and df_fijos_raw is not None:
    total_fijos = pd.to_numeric(df_fijos_raw.iloc[:, 1], errors='coerce').fillna(0).sum()
    fijo_uni = total_fijos / volumen_mensual

    # Asegurar numéricos en variables
    for col in ['Cantidad Compra', 'Precio Compra (S/)', 'Uso 80g', 'Uso 160g', 'Uso 320g']:
        df_var_raw[col] = pd.to_numeric(df_var_raw[col], errors='coerce').fillna(0)

    # El rendimiento_real es el "filtro" que divide el costo bruto para hallar el neto
    rendimiento_real = (1 - merma_quinua) * expansion_quinua
    precios_base = {'80g': 5.08, '160g': 9.31, '320g': 16.94}
    
    datos_prod, datos_lote, datos_ue, datos_sens_grafico = [], [], [], []
    
    for pres, p_venta in precios_base.items():
        gr_finales = int(pres.replace('g',''))
        kg_crudo_unit = (gr_finales / 1000.0) / rendimiento_real 
        mult_interior = 1 if pres == '80g' else (2 if pres == '160g' else 4)
        
        c_mp, c_emp, c_otros = 0.0, 0.0, 0.0
        
        for _, row in df_var_raw.iterrows():
            item = str(row.iloc[0]).lower()
            if any(k in item for k in ['mano de obra', 'movilidad', 'gestión']): continue
            
            p, c, u = row['Precio Compra (S/)'], row['Cantidad Compra'], row[f'Uso {pres}']
            if c == 0: continue
            
            costo_base_un = p / c
            
            if 'cite' in item:
                c_otros += costo_base_un * (kg_crudo_unit * 1000)
            elif 'envase interior' in item:
                c_emp += costo_base_un * mult_interior
            elif 'envase ext' in item:
                if pres in item: c_emp += costo_base_un
            elif any(k in item for k in ['bolsa', 'etiqueta', 'pouch', 'film']):
                c_emp += costo_base_un * u
            elif 'quinua' in item:
                # CORRECCIÓN DE CÉNTIMOS: Costo / Rendimiento Real
                c_mp += (p / (c * rendimiento_real)) * u
            elif 'agua' in item:
                c_mp += costo_base_un * u
            else:
                c_otros += costo_base_un * u
                
        c_mo = (jornal_mo / capacidad_mo_kg) * kg_crudo_unit
        c_mov = (costo_por_tanda / capacidad_tanda_kg) * kg_crudo_unit
        c_otros += c_mov
        
        c_var = c_mp + c_mo + c_emp + c_otros
        c_tot = c_var + fijo_uni
        margen = (p_venta - c_tot) / p_venta
        
        datos_prod.append({
            "Presentación": pres, "Costo MP (S/.)": c_mp, "Mano de Obra (S/.)": c_mo, 
            "Empaque (S/.)": c_emp, "Costos Otros (S/.)": c_otros, "Costos Variables (S/.)": c_var, 
            "Costos Fijos Unitario (S/.)": fijo_uni, "Costo Total Unitario (S/.)": c_tot, 
            "Precio de venta (Sin IGV)": p_venta, "Precio Sugerido (Inc. IGV)": p_venta * 1.18, "Margen (%)": margen
        })
        
        # Unit Economics
        contrib = p_venta - c_var
        datos_ue.append({
            "Presentación": pres, "Costo Unitario (Var)": c_var, "Precio": p_venta,
            "Contribución": contrib, "% Contribución": contrib / p_venta,
            "CAC estimado": cac_estimado, "Payback (ventas)": cac_estimado / contrib if contrib > 0 else 0
        })

    df_prod = pd.DataFrame(datos_prod)
    df_ue = pd.DataFrame(datos_ue)

    # --- TABLA 4: SENSIBILIDAD ---
    variaciones = [-0.15, -0.10, -0.05, 0.0, 0.05, 0.10, 0.15]
    datos_sens_tabla = []
    for v in variaciones:
        label = f"{'+' if v>0 else ''}{v*100:.0f}%"
        fila = {"Variación": label} # Cambiamos nombre para evitar error de 'Precio'
        for _, row in df_prod.iterrows():
            pn = row['Precio de venta (Sin IGV)'] * (1 + v)
            mn = (pn - row['Costo Total Unitario (S/.)']) / pn
            fila[f"Precio {row['Presentación']}"] = pn * 1.18
            fila[f"Margen {row['Presentación']}"] = mn
            datos_sens_grafico.append({"Variación": v, "Presentación": row['Presentación'], "Margen": mn})
        datos_sens_tabla.append(fila)
    df_sens = pd.DataFrame(datos_sens_tabla)

    # --- RENDERIZADO VISUAL ---
    def f_sol(x): return f"S/. {x:,.2f}" if isinstance(x, (int, float)) else x
    def f_pct(x): return f"{x*100:,.2f}%" if isinstance(x, (int, float)) else x

    st.header("1. Costos por producto (Unidad Producida)")
    f1 = {c: f_sol for c in df_prod.columns if '(S/.)' in c or 'Precio' in c}
    f1["Margen (%)"] = f_pct
    st.dataframe(df_prod.style.format(f1).map(lambda x: 'color: #ef4444' if isinstance(x, float) and x < 0 else 'color: #22c55e', subset=['Margen (%)']), use_container_width=True, hide_index=True)

    st.header("2. Unit Economics (Para Inversionistas)")
    st.dataframe(df_ue.style.format({"Costo Unitario (Var)": f_sol, "Precio": f_sol, "Contribución": f_sol, "% Contribución": f_pct, "CAC estimado": f_sol, "Payback (ventas)": "{:,.2f}"}), use_container_width=True, hide_index=True)

    st.header("3. Sensibilidad de Precios (Inc. IGV)")
    # El filtro ahora es más inteligente: solo aplica a columnas de precio y margen, no a la de 'Variación'
    f4 = {c: f_sol for c in df_sens.columns if 'Precio' in c}
    f4.update({c: f_pct for c in df_sens.columns if 'Margen' in c})
    st.dataframe(df_sens.style.format(f4).map(lambda x: 'color: #ef4444' if isinstance(x, float) and x < 0 else 'color: #22c55e', subset=[c for c in df_sens.columns if 'Margen' in c]), use_container_width=True, hide_index=True)

    st.markdown("---")
    st.subheader("📊 Gráfico de Sensibilidad de Márgenes")
    
    # Gráfico de Barras Agrupadas con Línea Base
    df_g = pd.DataFrame(datos_sens_grafico)
    fig = px.bar(df_g, x="Variación", y="Margen", color="Presentación", barmode="group", text_auto=".1%", title="Impacto del Precio en el Margen Neto")
    
    fig.update_yaxes(tickformat=".0%")
    fig.update_xaxes(tickmode='array', tickvals=variaciones, ticktext=[f"{'+' if v>0 else ''}{v*100:.0f}%" if v != 0 else "0%" for v in variaciones])
    
    # Línea base en 0.0 (Precio Actual)
    fig.add_vline(x=0.0, line_width=3, line_dash="dash", line_color="#1f2937", annotation_text="Punto de Equilibrio (Precio Base)", annotation_position="top left")
    
    st.plotly_chart(fig, use_container_width=True)

else:
    st.warning("Cargando datos...")