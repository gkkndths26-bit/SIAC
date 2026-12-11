import streamlit as st
import pulp
import math
import time
from datetime import datetime
import pytz

# --- CONSTANTES GLOBALES ---
MAX_CAJAS = 16
MAX_PRE_ESCANERES = 7

# Diccionario actualizado con análisis p80
factores_conversion = {
    "09:30": 1.02,
    "10:00": 1.06, "10:30": 1.06, "11:00": 1.5,  "11:30": 1.5,
    "12:00": 1.58, "12:30": 1.58, "13:00": 1.75, "13:30": 1.75,
    "14:00": 2.0,  "14:30": 2.0,  "15:00": 2.11, "15:30": 2.11,
    "16:00": 2.2,  "16:30": 2.2,  "17:00": 1.93, "17:30": 1.93,
    "18:00": 1.97, "18:30": 1.97, "19:00": 1.92, "19:30": 1.92,
    "20:00": 2.1,  "20:30": 2.1,  "21:00": 1.0,  "21:30": 1.0,
}

# --- CONFIGURACIÓN DE PÁGINA Y CSS PERSONALIZADO ---
st.set_page_config(page_title="SIAC V2", layout="centered")

st.markdown("""
<style>
    .stApp { background-color: #ffffff; }
    [data-testid="stNumberInputStepDown"], [data-testid="stNumberInputStepUp"] { display: none !important; }
    p, li, label, .stMarkdown, .stText, span { font-size: 1.3rem !important; color: #333333 !important; }
    .subtitulo-centrado { text-align: center; font-size: 1.8rem !important; color: #004B87 !important; font-weight: 600; margin-top: 5px; padding-top: 0px; margin-bottom: 20px; }
    button[kind="primary"] { background-color: #D32F2F !important; border-color: #D32F2F !important; color: white !important; font-weight: bold !important; }
    .stProgress > div > div > div > div { background-color: #D32F2F !important; }
    .tarjeta-azul { background-color: #004B87; padding: 20px 10px; border-radius: 12px; text-align: center; box-shadow: 0 4px 8px rgba(0,0,0,0.1); border: 1px solid #003366; margin-bottom: 10px; }
    .tarjeta-azul .numero-gigante { color: #ffffff !important; font-size: 4.5rem; font-weight: 900; line-height: 1; margin-bottom: 8px; }
    .tarjeta-azul .etiqueta-gigante { color: #e0e0e0 !important; font-size: 1.3rem; font-weight: 600; }
</style>
""", unsafe_allow_html=True)

# --- INTERFAZ: TÍTULOS ---
st.markdown("<h1 style='text-align: center; font-size: 7rem !important; color: #004B87 !important; font-weight: 900; margin-bottom: 0px; padding-bottom: 0px; line-height: 1;'>SIAC</h1>", unsafe_allow_html=True)
st.markdown("<h2 class='subtitulo-centrado'>Sistema Inteligente de Asignación de Cajas</h2>", unsafe_allow_html=True)
st.markdown("---")

# --- LÓGICA DE RELOJ DEL SISTEMA CON COLCHÓN DE 10 MINUTOS ---
zona_local = pytz.timezone('America/Mexico_City')
ahora = datetime.now(zona_local)
minuto_actual = ahora.minute
hora_actual = ahora.hour

if minuto_actual < 20:
    minuto_objetivo = "00"
    hora_objetivo = hora_actual
elif 20 <= minuto_actual < 50:
    minuto_objetivo = "30"
    hora_objetivo = hora_actual
else:
    minuto_objetivo = "00"
    hora_objetivo = hora_actual + 1
    if hora_objetivo == 24:
        hora_objetivo = 0

hora_formateada = f"{hora_objetivo:02d}:{minuto_objetivo}"
lista_horas = list(factores_conversion.keys())

# Interceptar y pre-seleccionar la hora
if hora_formateada in lista_horas:
    indice_defecto = lista_horas.index(hora_formateada)
else:
    indice_defecto = 0

# --- INTERFAZ: CAPTURA DE PARÁMETROS ---
col1, col2 = st.columns(2)
with col1:
    hora_bloque = st.selectbox("Hora de cierre del bloque:", lista_horas, index=indice_defecto)
    D_puerta = st.number_input("Clientes reportados en puerta:", min_value=0, step=1, value=None, placeholder="Ej. 150")
with col2:
    E = st.number_input("Empleados disponibles en piso:", min_value=0, step=1, value=None, placeholder="Ej. 10")

# --- BOTÓN DE EJECUCIÓN ---
if st.button("CALCULAR ASIGNACIÓN", type="primary", use_container_width=True):

    if D_puerta is None or E is None or D_puerta == 0 or E == 0:
        st.warning("⚠️ Ingresa un número mayor a 0 en clientes y empleados para calcular.")
        st.stop()

    factor = factores_conversion[hora_bloque]
    D = math.ceil(D_puerta * factor)

    with st.spinner('Analizando variables operativas...'):
        time.sleep(1)

    # --- MOTOR MATEMÁTICO PRINCIPAL (PuLP) ---
    modelo = pulp.LpProblem("Optimizacion_Ideal", pulp.LpMaximize)

    X1 = pulp.LpVariable("Cajeros", lowBound=0, cat='Integer')
    X2 = pulp.LpVariable("Pre_escaners", lowBound=0, cat='Integer')
    T = pulp.LpVariable("Cuentas_Trad", lowBound=0, cat='Integer')
    P = pulp.LpVariable("Cuentas_Pre", lowBound=0, cat='Integer')

    modelo += P, "Maximizar_Cuentas_Preescaneadas"

    modelo += 60 * T + 45 * P <= 1440 * X1, "Tope_Tiempo_Cajas"
    modelo += 35 * P <= 1440 * X2, "Tope_Tiempo_Pasillo"
    modelo += T + P == D, "Absorcion_Total_Demanda"
    modelo += P >= 0.30 * D, "Meta_Corporativa"
    modelo += X1 + X2 <= E, "Limite_Empleados"
    modelo += X1 <= MAX_CAJAS, "Limite_Cajas"
    modelo += X2 <= MAX_PRE_ESCANERES, "Limite_Maquinas"
    modelo += P <= 0.50 * D, "Techo_Realista"
    modelo += X1 >= X2 + 2, "Bufer_Anti_Panico"
    modelo += X1 >= X2, "Prioridad_Cajas"

    modelo.solve(pulp.PULP_CBC_CMD(msg=0))
    estado = pulp.LpStatus[modelo.status]

    # --- RESULTADOS VISUALES ---
    st.markdown("---")

    if estado == "Optimal":
        cajeros = int(X1.varValue)
        escaners = int(X2.varValue)
        preescaneadas = int(P.varValue)
        sobrantes = E - (cajeros + escaners)
        porcentaje = (preescaneadas / D) * 100 if D > 0 else 0

        st.success(f"✅ ESTADO: ÓPTIMO | Meta corporativa alcanzable para los **{D} tickets** esperados.")

        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown(f"<div class='tarjeta-azul'><div class='numero-gigante'>{cajeros}</div><div class='etiqueta-gigante'>Cajas</div></div>", unsafe_allow_html=True)
        with c2:
            st.markdown(f"<div class='tarjeta-azul'><div class='numero-gigante'>{escaners}</div><div class='etiqueta-gigante'>Pre-escáneres</div></div>", unsafe_allow_html=True)
        with c3:
            st.markdown(f"<div class='tarjeta-azul'><div class='numero-gigante'>{sobrantes}</div><div class='etiqueta-gigante'>Soporte Operativo</div></div>", unsafe_allow_html=True)

        st.write("")
        st.progress(porcentaje / 100, text=f"Meta global proyectada: {porcentaje:.1f}%")

        st.markdown("### Metas Individuales")
        if escaners > 0:
            cuentas_por_empleado = preescaneadas // escaners
            minimo_30 = math.ceil((0.30 * D) / escaners)
            st.write(f"- **Objetivo por empleado:** ~{cuentas_por_empleado} cuentas c/u")
            st.write(f"- **Mínimo indispensable (30%):** {minimo_30} cuentas c/u")

    else:
        # --- CÁLCULO OPCIÓN A Y B (SUPERVIVENCIA) ---
        cajeros_base = min(E, MAX_CAJAS)
        escaners_A = min(E - cajeros_base, MAX_PRE_ESCANERES)

        if escaners_A <= 0 and E >= 4:
            cajeros_A = cajeros_base - 1
            escaners_A = 1
        else:
            cajeros_A = cajeros_base

        if cajeros_A >= 3:
            pre_A_potencial = escaners_A * 41
            tiempo_cajas_A = cajeros_A * 1440
            max_pre_cajas = int(tiempo_cajas_A / 45)
            techo_realista = int(0.50 * D)

            pre_A = min(pre_A_potencial, max_pre_cajas, techo_realista)
            tiempo_restante_A = tiempo_cajas_A - (pre_A * 45)
            trad_A = int(tiempo_restante_A / 60) if tiempo_restante_A > 0 else 0

            total_A = pre_A + trad_A
            porcentaje_A = (pre_A / D) * 100 if D > 0 else 0
        else:
            total_A = 0
            escaners_A = 0
            cajeros_A = 0
            pre_A = 0
            porcentaje_A = 0

        cajeros_B = min(E, MAX_CAJAS)
        trad_B = int((cajeros_B * 1440) / 60)
        total_B = trad_B

        # --- MOTOR MATEMÁTICO DE RESCATE (MÍNIMO PERSONAL PARA 30%) ---
        modelo_rescate = pulp.LpProblem("Plan_de_Rescate", pulp.LpMinimize)

        X1_r = pulp.LpVariable("Cajeros_R", lowBound=0, cat='Integer')
        X2_r = pulp.LpVariable("Pre_escaners_R", lowBound=0, cat='Integer')
        T_r = pulp.LpVariable("Cuentas_Trad_R", lowBound=0, cat='Integer')
        P_r = pulp.LpVariable("Cuentas_Pre_R", lowBound=0, cat='Integer')

        # Prioridad 1: minimizar personal total. Prioridad 2: mantener pre-escaneo al mínimo indispensable.
        modelo_rescate += 10000 * (X1_r + X2_r) + P_r, "Minimizar_Personal_Y_Carga"

        modelo_rescate += 60 * T_r + 45 * P_r <= 1440 * X1_r, "Tope_Tiempo_Cajas_R"
        modelo_rescate += 35 * P_r <= 1440 * X2_r, "Tope_Tiempo_Pasillo_R"
        modelo_rescate += T_r + P_r == D, "Absorcion_Total_Demanda_R"
        modelo_rescate += P_r >= 0.30 * D, "Meta_Corporativa_R"
        modelo_rescate += X1_r <= MAX_CAJAS, "Limite_Cajas_R"
        modelo_rescate += X2_r <= MAX_PRE_ESCANERES, "Limite_Maquinas_R"
        modelo_rescate += P_r <= 0.50 * D, "Techo_Realista_R"
        modelo_rescate += X1_r >= X2_r + 2, "Bufer_Anti_Panico_R"
        modelo_rescate += X1_r >= X2_r, "Prioridad_Cajas_R"

        modelo_rescate.solve(pulp.PULP_CBC_CMD(msg=0))
        estado_rescate = pulp.LpStatus[modelo_rescate.status]

        st.error("⚠️ DÉFICIT DETECTADO: La demanda supera la capacidad física. El 30% corporativo no es matemáticamente factible.")

        st.markdown("### Alternativas de Supervivencia")
        tab1, tab2, tab3 = st.tabs(["Opción A", "Opción B", "Plan de Rescate"])

        with tab1:
            if total_A > 0:
                c1, c2 = st.columns(2)
                with c1:
                    st.markdown(f"<div class='tarjeta-azul'><div class='numero-gigante'>{cajeros_A}</div><div class='etiqueta-gigante'>Cajas</div></div>", unsafe_allow_html=True)
                with c2:
                    st.markdown(f"<div class='tarjeta-azul'><div class='numero-gigante'>{escaners_A}</div><div class='etiqueta-gigante'>Pre-escáneres</div></div>", unsafe_allow_html=True)
                st.write("")
                st.write(f"- **Resultado:** Se procesarán {total_A} de {D} tickets.")
                st.write(f"- **Pre-escaneo proyectado:** {pre_A} cuentas ({porcentaje_A:.1f}%)")
            else:
                st.write("Descartada por seguridad de fila.")

        with tab2:
            st.markdown(f"<div class='tarjeta-azul'><div class='numero-gigante'>{cajeros_B}</div><div class='etiqueta-gigante'>Cajas Totales</div></div>", unsafe_allow_html=True)
            st.write("")
            st.write(f"- **Resultado:** Se procesarán {total_B} de {D} tickets.")

        with tab3:
            if estado_rescate == "Optimal":
                cajeros_r = int(X1_r.varValue)
                escaners_r = int(X2_r.varValue)
                pre_r = int(P_r.varValue)
                total_personal_r = cajeros_r + escaners_r
                faltantes = total_personal_r - E
                porcentaje_r = (pre_r / D) * 100 if D > 0 else 0

                c1, c2, c3 = st.columns(3)
                with c1:
                    st.markdown(f"<div class='tarjeta-azul'><div class='numero-gigante'>+{faltantes}</div><div class='etiqueta-gigante'>Personal Extra</div></div>", unsafe_allow_html=True)
                with c2:
                    st.markdown(f"<div class='tarjeta-azul'><div class='numero-gigante'>{cajeros_r}</div><div class='etiqueta-gigante'>Cajas</div></div>", unsafe_allow_html=True)
                with c3:
                    st.markdown(f"<div class='tarjeta-azul'><div class='numero-gigante'>{escaners_r}</div><div class='etiqueta-gigante'>Pre-escáneres</div></div>", unsafe_allow_html=True)

                st.write("")
                st.write(f"- **Personal total requerido:** {total_personal_r} empleados ({E} cobrando + {faltantes} de apoyo).")
                st.write(f"- **Meta de pre-escaneo:** {pre_r} cuentas en total ({porcentaje_r:.1f}% de los {D} tickets).")
                if escaners_r > 0:
                    cuentas_por_escaner_r = math.ceil(pre_r / escaners_r)
                    st.write(f"- **Objetivo por pre-escáner:** {cuentas_por_escaner_r} cuentas c/u.")
            else:
                st.warning("La demanda supera la capacidad máxima instalada de la sucursal (16 cajas y 7 pre-escáneres). No es viable alcanzar el 30% con personal adicional; opera con la Opción A o B.")
