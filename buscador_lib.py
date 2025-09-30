# buscador_lib.py
import sqlite3, os, time
from typing import Dict, Any
from sqlalchemy import create_engine, text
from cache_lib import init_cache, get_cached, set_cached

LOCAL_DB_PATH = os.environ.get('LOCAL_INFONAVIT_DB', 'infonavit.db')
TABLE_NAME = os.environ.get('INFONAVIT_TABLE', 'personas')
PHONE_COL = os.environ.get('INFONAVIT_PHONE_COL', 'TELEFONOCELULAR')
REMOTE_DATABASE_URL = os.environ.get('REMOTE_DATABASE_URL')

init_cache()

def _digits(s): return ''.join(ch for ch in str(s) if ch.isdigit())

def buscar_numero_hibrido(telefono: str, timeout_seconds: int = 20) -> Dict:
    cached = get_cached(telefono)
    if cached:
        cached['cached'] = True
        return cached
    nd = _digits(telefono or '')
    if not nd:
        res = {'status':'invalid','detalle':'sin dígitos','telefono_querido':telefono}
        set_cached(telefono, res['status'])
        return res
    candidates = [nd] + ([nd[-10:]] if len(nd)>10 else [])
    start = time.time()
    # local sqlite search
    try:
        if os.path.exists(LOCAL_DB_PATH):
            conn = sqlite3.connect(LOCAL_DB_PATH, timeout=5)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            for cand in candidates:
                cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE {PHONE_COL} = ? LIMIT 1", (cand,))
                row = cur.fetchone()
                if row:
                    datos = dict(row)
                    res = {'status':'encontrado','telefono_usado':cand,'query_type':'exact_sqlite','datos':datos,'telefono_querido':telefono}
                    set_cached(telefono, res['status'], 'local_sqlite', datos)
                    conn.close()
                    return res
                if time.time()-start>timeout_seconds:
                    set_cached(telefono, 'error_timeout')
                    conn.close()
                    return {'status':'error_timeout','detalle':'timeout sqlite','telefono_querido':telefono}
            # suffix match
            try:
                cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE substr({PHONE_COL}, -10) = ? LIMIT 1", (candidates[-1],))
                row = cur.fetchone()
                if row:
                    datos = dict(row)
                    res = {'status':'encontrado','telefono_usado':candidates[-1],'query_type':'suffix_sqlite','datos':datos,'telefono_querido':telefono}
                    set_cached(telefono, res['status'], 'local_sqlite_suffix', datos)
                    conn.close()
                    return res
            except Exception:
                pass
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE {PHONE_COL} LIKE ? LIMIT 1", ('%'+candidates[-1],))
            row = cur.fetchone()
            if row:
                datos = dict(row)
                res = {'status':'encontrado','telefono_usado':candidates[-1],'query_type':'like_sqlite','datos':datos,'telefono_querido':telefono}
                set_cached(telefono, res['status'], 'local_sqlite_like', datos)
                conn.close()
                return res
            conn.close()
    except Exception:
        pass
    # remote postgres fallback
    if REMOTE_DATABASE_URL:
        try:
            engine = create_engine(REMOTE_DATABASE_URL, connect_args={'connect_timeout':timeout_seconds})
            with engine.connect() as conn:
                sfx = candidates[-1]
                q = text(f"SELECT * FROM {TABLE_NAME} WHERE {PHONE_COL} = :n LIMIT 1")
                r = conn.execute(q, {'n': sfx}).fetchone()
                if r:
                    datos = dict(r._mapping)
                    res = {'status':'encontrado','telefono_usado':sfx,'query_type':'exact_pg','datos':datos,'telefono_querido':telefono}
                    set_cached(telefono, res['status'], 'remote_pg', datos)
                    return res
                try:
                    q2 = text(f"SELECT * FROM {TABLE_NAME} WHERE RIGHT({PHONE_COL},10)=:s LIMIT 1")
                    r2 = conn.execute(q2, {'s': sfx}).fetchone()
                    if r2:
                        datos = dict(r2._mapping)
                        res = {'status':'encontrado','telefono_usado':sfx,'query_type':'suffix_pg','datos':datos,'telefono_querido':telefono}
                        set_cached(telefono, res['status'], 'remote_pg_suffix', datos)
                        return res
                except Exception:
                    pass
                q3 = text(f"SELECT * FROM {TABLE_NAME} WHERE {PHONE_COL} LIKE :p LIMIT 1")
                r3 = conn.execute(q3, {'p':'%'+sfx}).fetchone()
                if r3:
                    datos = dict(r3._mapping)
                    res = {'status':'encontrado','telefono_usado':sfx,'query_type':'like_pg','datos':datos,'telefono_querido':telefono}
                    set_cached(telefono, res['status'], 'remote_pg_like', datos)
                    return res
        except Exception:
            pass
    set_cached(telefono, 'no_encontrado')
    return {'status':'no_encontrado','telefono_querido':telefono}
