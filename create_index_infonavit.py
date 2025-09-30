# create_index_infonavit.py
import sqlite3, os
DB_FILE = os.environ.get('LOCAL_INFONAVIT_DB','infonavit.db')
TABLE_NAME = os.environ.get('INFONAVIT_TABLE','personas')
PHONE_COL = os.environ.get('INFONAVIT_PHONE_COL','TELEFONOCELULAR')
if not os.path.exists(DB_FILE):
    print('DB not found:', DB_FILE)
else:
    conn = sqlite3.connect(DB_FILE); cur = conn.cursor()
    cur.execute(f'CREATE INDEX IF NOT EXISTS idx_{PHONE_COL} ON {TABLE_NAME}({PHONE_COL});')
    conn.commit(); conn.close(); print('Índice creado o ya existía.')
