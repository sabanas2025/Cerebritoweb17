# streamlit_app.py
import streamlit as st, sqlite3, os, json, bcrypt, base64, random, string, time
from datetime import datetime
from pathlib import Path
from cerebrito import render_cerebrito_app
from cache_lib import init_cache

APP_DIR = Path(__file__).parent
DB_USERS = APP_DIR / 'users_v17.db'
SESS_DIR = APP_DIR / '.sessions'; SESS_DIR.mkdir(exist_ok=True)
init_cache()

def init_db():
    conn = sqlite3.connect(DB_USERS); cur = conn.cursor()
    cur.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        username TEXT UNIQUE,
        password_hash TEXT,
        email TEXT,
        role TEXT,
        verified INTEGER DEFAULT 0,
        verify_code TEXT,
        credits INTEGER DEFAULT 0,
        created_at TEXT
    )''')
    conn.commit()
    cur.execute('SELECT COUNT(1) FROM users'); 
    if cur.fetchone()[0]==0:
        pw = bcrypt.hashpw('1234'.encode(), bcrypt.gensalt()).decode()
        cur.execute('INSERT INTO users (username,password_hash,email,role,verified,credits,created_at) VALUES (?,?,?,?,?,?,?)', ('admin',pw,'admin@example.com','superadmin',1,999999,datetime.utcnow().isoformat()))
        conn.commit()
    conn.close()

def get_user(username):
    conn = sqlite3.connect(DB_USERS); conn.row_factory = sqlite3.Row; cur = conn.cursor()
    cur.execute('SELECT * FROM users WHERE username=?',(username,)); r = cur.fetchone(); conn.close(); return dict(r) if r else None

def get_user_by_id(uid):
    conn = sqlite3.connect(DB_USERS); conn.row_factory = sqlite3.Row; cur = conn.cursor()
    cur.execute('SELECT * FROM users WHERE id=?',(uid,)); r = cur.fetchone(); conn.close(); return dict(r) if r else None

def create_verify_code():
    return ''.join(random.choices(string.digits, k=6))

def save_session_file(uid):
    p = SESS_DIR / f'session_{uid}.json'; p.write_text(json.dumps({'user_id':uid,'created':int(time.time())}), encoding='utf-8')

def load_session_any():
    for p in SESS_DIR.glob('session_*.json'):
        try:
            d = json.loads(p.read_text(encoding='utf-8')); uid = d.get('user_id')
            if uid: return uid
        except Exception:
            pass
    return None

init_db()
if 'user_id' not in st.session_state:
    uid = load_session_any()
    if uid:
        u = get_user_by_id(uid)
        if u:
            st.session_state['user_id']=u['id']; st.session_state['username']=u['username']; st.session_state['role']=u['role']

st.session_state.setdefault('user_id', None); st.session_state.setdefault('username', None); st.session_state.setdefault('role', None)

def cambiar_password(uid):
    st.subheader('Cambiar contraseña')
    old = st.text_input('Contraseña actual', type='password', key='oldpw'+str(uid))
    new = st.text_input('Nueva contraseña', type='password', key='newpw'+str(uid))
    if st.button('Cambiar contraseña', key='chg_'+str(uid)):
        u = get_user_by_id(uid)
        if not bcrypt.checkpw(old.encode(), u['password_hash'].encode()):
            st.error('Contraseña actual incorrecta.')
        else:
            ph = bcrypt.hashpw(new.encode(), bcrypt.gensalt()).decode()
            conn = sqlite3.connect(DB_USERS); cur = conn.cursor(); cur.execute('UPDATE users SET password_hash=? WHERE id=?',(ph,uid)); conn.commit(); conn.close()
            st.success('Contraseña cambiada correctamente.')

def admin_panel(u):
    st.header('Panel de administración')
    conn = sqlite3.connect(DB_USERS); conn.row_factory = sqlite3.Row; cur = conn.cursor()
    cur.execute('SELECT * FROM users ORDER BY id'); rows = cur.fetchall()
    for r in rows:
        cols = st.columns([2,1,1,1,1])
        cols[0].markdown(f"**{r['username']}** ({r['role']}) - {r['email']}")
        cols[1].markdown(f"Créditos: {r['credits']}")
        if cols[2].button(f"+10_{r['id']}"):
            cur.execute('UPDATE users SET credits=credits+10 WHERE id=?',(r['id'],)); conn.commit(); st.success('Créditos añadidos.')
        if cols[3].button(f"-10_{r['id']}"):
            cur.execute('UPDATE users SET credits=CASE WHEN credits>=10 THEN credits-10 ELSE 0 END WHERE id=?',(r['id'],)); conn.commit(); st.success('Créditos descontados.')
        if st.session_state.get('role') == 'superadmin' and r['username'] != 'admin':
            if cols[4].button(f"Eliminar_{r['id']}"):
                cur.execute('DELETE FROM users WHERE id=?',(r['id'],)); conn.commit(); st.success('Usuario eliminado.')
    conn.close()
    st.markdown('---')
    st.subheader('Crear usuario')
    with st.form('crear_usr'):
        nombre = st.text_input('Usuario'); email = st.text_input('Email'); pw = st.text_input('Contraseña', type='password')
        rol = st.selectbox('Rol', ['user','admin'] if st.session_state.get('role')=='superadmin' else ['user'])
        credits = st.number_input('Créditos iniciales', min_value=0, value=0)
        if st.form_submit_button('Crear'):
            if get_user(nombre): st.error('Usuario ya existe.')
            else:
                code = create_verify_code()
                ph = bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()
                conn = sqlite3.connect(DB_USERS); cur = conn.cursor()
                cur.execute('INSERT INTO users (username,password_hash,email,role,verified,verify_code,credits,created_at) VALUES (?,?,?,?,?,?,?,?)',
                            (nombre,ph,email,rol,0,code,credits,datetime.utcnow().isoformat()))
                conn.commit(); conn.close()
                st.success(f'Usuario creado. Código de verificación (simulado): {code} - En producción se enviará via SMTP.')

def main():
    st.set_page_config(page_title='MiControlKit v17', layout='wide')
    if st.session_state['user_id'] is None:
        st.title('MiControlKit v17 - Iniciar sesión / Registrar / Confirmar')
        c1,c2 = st.columns(2)
        with c1:
            st.subheader('Iniciar sesión')
            lu = st.text_input('Usuario', key='login_u'); lp = st.text_input('Contraseña', type='password', key='login_p')
            if st.button('Entrar'):
                user = get_user(lu)
                if not user: st.error('Usuario no encontrado.')
                elif not bcrypt.checkpw(lp.encode(), user['password_hash'].encode()): st.error('Contraseña inválida.')
                elif not user.get('verified',0): st.warning('Cuenta no verificada. Por favor confirme con su código de 6 dígitos.')
                else:
                    st.session_state['user_id']=user['id']; st.session_state['username']=user['username']; st.session_state['role']=user['role']
                    save_session_file(user['id']); st.success('Bienvenido '+user['username']); render_cerebrito_app(user= user); return
            st.markdown('---')
            st.subheader('Confirmar cuenta')
            cu = st.text_input('Usuario a confirmar', key='cf_user'); ccode = st.text_input('Código (6 dígitos)', key='cf_code')
            if st.button('Confirmar'):
                u = get_user(cu)
                if not u: st.error('Usuario no encontrado.')
                elif u.get('verified',0): st.info('Usuario ya verificado.')
                elif str(u.get('verify_code')) == str(ccode):
                    conn=sqlite3.connect(DB_USERS); cur=conn.cursor(); cur.execute('UPDATE users SET verified=1, verify_code=NULL WHERE username=?',(cu,)); conn.commit(); conn.close()
                    st.success('Cuenta verificada. Ahora puede iniciar sesión.')
                else:
                    st.error('Código incorrecto.')
        with c2:
            st.subheader('Registrar nueva cuenta')
            ru = st.text_input('Usuario nuevo', key='reg_u'); re = st.text_input('Email', key='reg_e'); rp = st.text_input('Contraseña', type='password', key='reg_p')
            if st.button('Registrar'):
                if not ru or not re or not rp: st.error('Completa los campos.')
                elif get_user(ru): st.error('Usuario existe.')
                else:
                    code = create_verify_code()
                    ph = bcrypt.hashpw(rp.encode(), bcrypt.gensalt()).decode()
                    conn = sqlite3.connect(DB_USERS); cur = conn.cursor()
                    cur.execute('INSERT INTO users (username,password_hash,email,role,verified,verify_code,credits,created_at) VALUES (?,?,?,?,?,?,?,?)', (ru,ph,re,'user',0,code,0,datetime.utcnow().isoformat()))
                    conn.commit(); conn.close()
                    st.success(f'Usuario creado. Código de verificación (simulado): {code} - En producción se enviará via SMTP.')
    else:
        u = get_user_by_id(st.session_state['user_id'])
        st.sidebar.write(f"Conectado: {u['username']} ({u['role']})")
        if st.sidebar.button('Cerrar sesión'):
            uid = st.session_state.get('user_id')
            for p in SESS_DIR.glob(f"session_{uid}*.json"):
                try: p.unlink()
                except: pass
            st.session_state['user_id']=None; st.session_state['username']=None; st.session_state['role']=None
            try:
                if hasattr(st, 'experimental_rerun'):
                    st.experimental_rerun()
                else:
                    st.experimental_set_query_params(_reload=int(time.time()))
            except Exception:
                pass
        if st.sidebar.button('Cambiar contraseña'):
            cambiar_password(st.session_state['user_id'])
        nav = st.sidebar.radio('Secciones', ['Aplicación','Panel Admin'] if u['role'] in ('admin','superadmin') else ['Aplicación'])
        if nav=='Aplicación': render_cerebrito_app(user= u)
        else:
            admin_panel(u)

if __name__=='__main__': main()
