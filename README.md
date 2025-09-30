MiControlKit v17 - Instrucciones rápidas

1) Descomprime el ZIP y coloca infonavit.db en la misma carpeta (si la tienes).
2) Crear y activar virtualenv (recomendado con Python 3.10/3.11):
   python -m venv .venv
   .\.venv\Scripts\activate    (Windows)
   source .venv/bin/activate     (Linux/Mac)
3) pip install -r requirements.txt
4) streamlit run streamlit_app.py
5) Usuario inicial: admin / 1234 (superadmin creado al iniciar si no existe users_v17.db)

Notas:
- No pongas 'sqlite3' en requirements.txt (es parte de la librería estándar).
- Si no tienes folium/streamlit-folium, el código usará st.map como fallback.
- Ejecuta create_index_infonavit.py para crear índice sobre TELEFONOCELULAR.
- Archivos persistentes: users_v17.db, search_index.db, .sessions/
