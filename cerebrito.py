# cerebrito.py
import streamlit as st, pandas as pd, io, time
from collections import Counter
import matplotlib.pyplot as plt
from buscador_lib import buscar_numero_hibrido
from io import BytesIO
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from datetime import datetime

try:
    import folium
    from streamlit_folium import st_folium
    FOLIUM_AVAILABLE = True
except Exception:
    FOLIUM_AVAILABLE = False

def limpiar_numero(x):
    import pandas as pd
    s = ''.join(ch for ch in str(x) if ch.isdigit()) if pd.notna(x) else ''
    if len(s)==10: return s
    if len(s)>10: return s[-10:]
    return None

def sha256_bytes(b):
    import hashlib; return hashlib.sha256(b).hexdigest()

def generar_pdf_compact(items, meta):
    ded={}
    for it in items:
        t=it['telefono']; ded.setdefault(t,{'telefono':t,'count':0,'status':it.get('status'),'datos':it.get('datos')})
        ded[t]['count']+=it.get('count',0)
        if ded[t]['status']!='encontrado' and it.get('status')=='encontrado': ded[t]['status']='encontrado'; ded[t]['datos']=it.get('datos')
    buf=BytesIO(); styles=getSampleStyleSheet(); normal=styles['Normal']; title=styles['Title']
    elems=[Paragraph('REPORTE FINAL',title), Spacer(1,6), Paragraph('Fecha: '+datetime.utcnow().isoformat(), normal)]
    rows=[['Teléfono','Veces','Status']]+[[v['telefono'],str(v['count']),v['status']] for v in ded.values()]
    t=Table(rows, colWidths=[120,80,220]); t.setStyle(TableStyle([('GRID',(0,0),(-1,-1),0.25,colors.grey)])); elems.append(t)
    elems.append(PageBreak())
    for v in ded.values():
        elems.append(Paragraph('Tel: '+v['telefono']+'  Veces: '+str(v['count']), normal))
        if v['status']=='encontrado' and isinstance(v.get('datos'), dict):
            for k,val in v['datos'].items(): elems.append(Paragraph(f"{k}: {val}", normal))
        else: elems.append(Paragraph('No encontrado en Infonavit2025', normal))
        elems.append(Spacer(1,6))
    SimpleDocTemplate(buf, pagesize=letter).build(elems); buf.seek(0); return buf

def render_cerebrito_app(user=None):
    st.title('Cerebrito — Analizador Unificado (v17)')
    archivo = st.file_uploader('Sube archivo (.csv/.xlsx)', type=['csv','xlsx'])
    if not archivo:
        st.info('Sube un archivo para comenzar.')
        return
    inicio = st.number_input('Fila de inicio (1 = primera fila de datos)', min_value=1, value=1)
    modo = st.radio('Modo de carga', ['Preview','Cargar X filas','Cargar todo'], index=0)
    filas_a = None
    if modo == 'Cargar X filas':
        filas_a = st.number_input('Máx filas a cargar', min_value=10, value=1000)
    mostrar_filas = st.number_input('Mostrar filas (preview)', min_value=1, max_value=1000, value=10)
    try:
        contenido = archivo.getvalue()
    except:
        contenido = archivo.read()
    sha = sha256_bytes(contenido); st.write('SHA256 del archivo:', sha)
    try:
        header_row = inicio-1 if inicio>1 else 0
        if archivo.name.lower().endswith('.csv'):
            df = pd.read_csv(io.BytesIO(contenido), header=header_row, nrows=filas_a, low_memory=False)
        else:
            df = pd.read_excel(io.BytesIO(contenido), header=header_row, nrows=filas_a)
    except Exception as e:
        st.error('Error leyendo el archivo: ' + str(e)); return
    st.subheader('Vista previa'); st.dataframe(df.head(mostrar_filas))
    cols = list(df.columns)
    def detectar(cols): return [c for c in cols if any(k in str(c).lower() for k in ('tel','cel','phone','movil'))]
    det = detectar(cols)
    ent_default = det[0] if det else (cols[0] if cols else None)
    sal_default = det[1] if len(det)>1 else (cols[1] if len(cols)>1 else ent_default)
    st.markdown('Selecciona columnas:')
    col_ent = st.selectbox('Entrantes', cols, index=cols.index(ent_default) if ent_default in cols else 0)
    col_sal = st.selectbox('Salientes', cols, index=cols.index(sal_default) if sal_default in cols else (1 if len(cols)>1 else 0))
    col_fecha = st.selectbox('Columna - Fecha (opcional)', [None]+cols, index=0)
    col_hora = st.selectbox('Columna - Hora (opcional)', [None]+cols, index=0)
    col_lat = st.selectbox('Columna - Latitud (opcional)', [None]+cols, index=0)
    col_lon = st.selectbox('Columna - Longitud (opcional)', [None]+cols, index=0)
    if 'search_cache' not in st.session_state: st.session_state['search_cache'] = {}
    if st.button('Analizar y Buscar (Top10)'):
        t0 = time.time(); st.info('Iniciando análisis...')
        entr = [limpiar_numero(x) for x in df[col_ent].astype(str).tolist()] if col_ent in df.columns else []
        sal = [limpiar_numero(x) for x in df[col_sal].astype(str).tolist()] if col_sal in df.columns else []
        entr = [x for x in entr if x]; sal = [x for x in sal if x]
        top_ent = Counter(entr).most_common(10); top_sal = Counter(sal).most_common(10)
        if top_ent:
            st.subheader('Top 10 - Entrantes')
            df_ent = pd.DataFrame(top_ent, columns=['Número','Veces']).sort_values('Veces', ascending=True)
            fig, ax = plt.subplots(figsize=(7,4)); ys = list(df_ent['Número'].astype(str)); vals = list(df_ent['Veces'])
            ax.barh(ys, vals); ax.set_title('Top 10 Entrantes'); st.pyplot(fig)
        if top_sal:
            st.subheader('Top 10 - Salientes')
            df_sal = pd.DataFrame(top_sal, columns=['Número','Veces']).sort_values('Veces', ascending=True)
            fig2, ax2 = plt.subplots(figsize=(7,4)); ys2 = list(df_sal['Número'].astype(str)); vals2 = list(df_sal['Veces'])
            ax2.barh(ys2, vals2); ax2.set_title('Top 10 Salientes'); st.pyplot(fig2)
        def dia_pico(columna, label):
            if not columna or columna not in df.columns: return None
            tmp = df.copy(); tmp['fecha_parsed'] = pd.to_datetime(tmp[columna], errors='coerce'); tmp = tmp.dropna(subset=['fecha_parsed'])
            if tmp.empty: return None
            dias = tmp['fecha_parsed'].dt.day_name(); res = dias.value_counts(); dia = res.index[0]; count = int(res.iloc[0]); return f"En {label} el día {dia} hubo {count} llamadas (máximo)"
        pico_ent = dia_pico(col_fecha, 'Entrantes'); pico_sal = dia_pico(col_fecha, 'Salientes')
        if pico_ent: st.info(pico_ent)
        if pico_sal: st.info(pico_sal)
        order = []
        for n,_ in top_ent:
            if n and n not in order: order.append(n)
        for n,_ in top_sal:
            if n and n not in order: order.append(n)
        st.subheader('Búsqueda incremental en Infonavit (1x1)')
        placeholders = {n: st.empty() for n in order}
        barra = st.progress(0)
        resultados = []
        cache = st.session_state.get('search_cache', {})
        total = len(order) or 1
        for idx, n in enumerate(order, start=1):
            try:
                if n in cache:
                    res = cache[n]; res['_cached'] = True
                else:
                    res = buscar_numero_hibrido(n, timeout_seconds=20)
                    cache[n] = res
            except Exception as e:
                res = {'status':'error','detalle':str(e)}
            ph = placeholders[n]
            if res.get('status')=='encontrado':
                ph.success(f"{n} → encontrado ({res.get('query_type')})")
            elif res.get('status')=='no_encontrado':
                ph.info(f"{n} → Celular no encontrado en Infonavit2025")
            elif res.get('status') in ('error_timeout','error_remote'):
                ph.warning(f"{n} → Timeout/Error: {res.get('detalle')}")
            else:
                ph.info(f"{n} → {res.get('detalle')}")
            percent = int(idx/total*100)
            barra.progress(percent)
            elapsed = time.time() - t0
            avg = elapsed/idx if idx>0 else 0
            rem = avg*(total-idx)
            def ms(secs):
                m = int(secs//60); s = int(secs%60); return f"{m:02d}:{s:02d}"
            st.write(f'Procesados: {idx}/{total} · Progreso: {percent}% · Transcurrido: {ms(elapsed)} · Estimado restante: {ms(rem)}')
            resultados.append({'telefono':n,'count':dict(top_ent+top_sal).get(n,0),'status':res.get('status'),'datos':res.get('datos') if res.get('status')=='encontrado' else None})
        st.session_state['search_cache'] = cache
        coords = {}
        if col_lat and col_lon and col_lat in df.columns and col_lon in df.columns:
            lat_series = pd.to_numeric(df[col_lat], errors='coerce').dropna()
            lon_series = pd.to_numeric(df[col_lon], errors='coerce').dropna()
            valid_pairs = df.loc[pd.to_numeric(df[col_lat], errors='coerce').notna() & pd.to_numeric(df[col_lon], errors='coerce').notna(), [col_ent, col_lat, col_lon]]
            if not valid_pairs.empty:
                try:
                    center_lat = float(lat_series.mean()); center_lon = float(lon_series.mean())
                except Exception:
                    first = valid_pairs.iloc[0]; center_lat = float(pd.to_numeric(first[col_lat], errors='coerce')); center_lon = float(pd.to_numeric(first[col_lon], errors='coerce'))
                rows = []
                keys = list(dict(top_ent + top_sal).keys())
                for num in keys:
                    sub = valid_pairs.loc[valid_pairs[col_ent].astype(str).apply(limpiar_numero) == str(num)]
                    if not sub.empty:
                        try:
                            lat = float(pd.to_numeric(sub[col_lat], errors='coerce').mode().iloc[0])
                            lon = float(pd.to_numeric(sub[col_lon], errors='coerce').mode().iloc[0])
                            rows.append({'tel':str(num),'lat':lat,'lon':lon,'count':len(sub)})
                        except Exception:
                            pass
                if rows:
                    st.subheader('Coordenadas detectadas y mapas')
                    st.dataframe(pd.DataFrame(rows))
                    if FOLIUM_AVAILABLE:
                        m = folium.Map(location=[center_lat, center_lon], zoom_start=8)
                        for r in rows: folium.Marker([r['lat'], r['lon']], popup=f"{r['tel']} ({r['count']})").add_to(m)
                        st_folium(m, width=700, height=450)
                    else:
                        map_df = pd.DataFrame([{'lat':r['lat'],'lon':r['lon']} for r in rows])
                        st.map(map_df)
                    for r in rows:
                        g = f"https://www.google.com/maps?q={r['lat']},{r['lon']}"
                        s = f"https://www.google.com/maps/@?api=1&map_action=pano&viewpoint={r['lat']},{r['lon']}"
                        st.markdown(f"- **{r['tel']}** · <a href='{g}' target='_blank'>Ver mapa</a> · <a href='{s}' target='_blank'>Street View</a>", unsafe_allow_html=True)
        st.session_state['last_analysis'] = {'top_ent':top_ent,'top_sal':top_sal,'coords':coords,'resultados':resultados,'filename':getattr(archivo,'name','upload'),'sha256':sha}
        st.success('Análisis completado.')
    if st.session_state.get('last_analysis') and st.button('Generar PDF final (compacto)'):
        la = st.session_state['last_analysis']; buf = generar_pdf_compact(la['resultados'], {'filename':la['filename'],'sha256':la['sha256']})
        st.download_button('Descargar PDF', data=buf.getvalue(), file_name='CEREBRITO_v17.pdf', mime='application/pdf')
