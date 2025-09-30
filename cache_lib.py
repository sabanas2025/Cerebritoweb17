# cache_lib.py
import sqlite3, os, json
DB = os.environ.get('SEARCH_CACHE_DB','search_index.db')

def init_cache():
    conn = sqlite3.connect(DB)
    cur = conn.cursor()
    cur.execute('''
    CREATE TABLE IF NOT EXISTS searches (
        id INTEGER PRIMARY KEY,
        telefono TEXT UNIQUE,
        status TEXT,
        source TEXT,
        datos TEXT,
        last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    conn.commit()
    conn.close()

def get_cached(telefono):
    conn = sqlite3.connect(DB); conn.row_factory = sqlite3.Row; cur = conn.cursor()
    try:
        cur.execute('SELECT * FROM searches WHERE telefono=?',(telefono,))
        r = cur.fetchone()
    finally:
        conn.close()
    if r:
        return {'telefono': r['telefono'], 'status': r['status'], 'source': r['source'], 'datos': json.loads(r['datos']) if r['datos'] else None}
    return None

def set_cached(telefono, status, source=None, datos=None):
    conn = sqlite3.connect(DB); cur = conn.cursor()
    dstr = json.dumps(datos, ensure_ascii=False) if datos else None
    cur.execute('INSERT OR REPLACE INTO searches (telefono,status,source,datos,last_seen) VALUES (?,?,?,?,CURRENT_TIMESTAMP)', (telefono,status,source,dstr))
    conn.commit(); conn.close()
