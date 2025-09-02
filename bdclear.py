import pandas as pd
import pymysql
from rapidfuzz import process, fuzz
import json
import re
from sqlalchemy import create_engine
engine = create_engine("mysql+pymysql://root:@localhost/lpq?charset=utf8mb4")

# --- CONFIGURACIÓN BASE DE DATOS ---
DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "",
    "database": "lpq",
    "charset": "utf8mb4"
}

STOPWORDS = {"dr", "dra", "dr.", "dra.", "sr", "sra", "sr.", "sra.", "lic", "lic."}
def consolidar_medicos(conn, df, archivo_salida="medicos_consolidados.json"):
    # --- 1. Traer casos por médico ---
    query = """
        SELECT c.medico AS medico_id, COUNT(*) AS total_casos
        FROM caso c
        GROUP BY c.medico
    """
    # Usa pandas con SQLAlchemy engine o con conn
    casos_df = pd.read_sql(query, conn)  # o engine si prefieres

    # Agregar columna total_casos al DataFrame original
    df = df.merge(casos_df, left_on="id", right_on="medico_id", how="left")
    df["total_casos"] = df["total_casos"].fillna(0).astype(int)

    cursor = conn.cursor()
    medicos_consolidados = []

    for gid, grupo in df.groupby("grupo_id"):
        if len(grupo) == 1:
            # No hay repetidos, solo agregar al JSON
            m = grupo.iloc[0].to_dict()
            m["ids_desactivados"] = []
            medicos_consolidados.append(m)
            continue

        # Elegir ganador: más casos, si empatan -> menor ID
        grupo_sorted = grupo.sort_values(by=["total_casos", "id"], ascending=[False, True])
        ganador = grupo_sorted.iloc[0].copy()
        ids_grupo = grupo_sorted["id"].tolist()

        # Completar email si le falta y actualizar BD
        if not ganador["email"] or ganador["email"].strip() == "":
            candidatos = grupo_sorted[grupo_sorted["email"].notna() & (grupo_sorted["email"].str.strip() != "")]
            if not candidatos.empty:
                ganador["email"] = candidatos.iloc[0]["email"]

        # Completar tel si le falta y actualizar BD
        if not ganador["tel"] or str(ganador["tel"]).strip() == "":
            candidatos = grupo_sorted[grupo_sorted["tel"].notna() & (grupo_sorted["tel"].astype(str).str.strip() != "")]
            if not candidatos.empty:
                ganador["tel"] = candidatos.iloc[0]["tel"]

        # --- Actualizar BD ---
        # Activar ganador y actualizar email/tel si los ha tomado de otro miembro
        cursor.execute(
            "UPDATE medico SET activo = 1, email=%s, tel=%s WHERE id=%s",
            (ganador["email"], ganador["tel"], int(ganador["id"]))
        )

        # Desactivar los demás
        ids_desactivar = [i for i in ids_grupo if i != ganador["id"]]
        if ids_desactivar:
            cursor.executemany("UPDATE medico SET activo = 0 WHERE id=%s", [(i,) for i in ids_desactivar])

        # Guardar info para JSON
        ganador["ids_desactivados"] = ids_desactivar
        medicos_consolidados.append(ganador.to_dict())

    conn.commit()

    # Guardar JSON
    with open(archivo_salida, "w", encoding="utf-8") as f:
        json.dump(medicos_consolidados, f, ensure_ascii=False, indent=4)

    print(f"✅ Consolidación terminada. Archivo generado: {archivo_salida}")

def contar_medicos_unicos(df):
    """
    Calcula cuántos médicos únicos quedarían si quitamos repetidos,
    dejando solo uno por grupo.
    """
    # Contar total de grupos (cada grupo cuenta como 1 médico único)
    total_unicos = df['grupo_id'].nunique()

    print(f"👨‍⚕️ Total de médicos únicos: {total_unicos}")
    return total_unicos
    
def contar_medicos_unicos_con_casos(conn, df):
    """
    Calcula médicos únicos dejando solo al de más casos en grupos repetidos.
    
    Args:
        conn: conexión pymysql
        df: DataFrame de médicos con 'grupo_id'
    """
    # --- 1. Contar casos por médico ---
    query = """
        SELECT caso AS medico_id, COUNT(*) AS total_casos
        FROM caso
        GROUP BY caso
    """
    casos_df = pd.read_sql(query, conn)

    # --- 2. Unir con DataFrame de médicos ---
    df = df.merge(casos_df, left_on="id", right_on="medico_id", how="left")
    df["total_casos"] = df["total_casos"].fillna(0).astype(int)

    # --- 3. Elegir al ganador de cada grupo ---
    medicos_unicos = []
    for gid, grupo in df.groupby("grupo_id"):
        if len(grupo) > 1:
            ganador = grupo.loc[grupo["total_casos"].idxmax()]
            medicos_unicos.append(ganador["id"])
        else:
            medicos_unicos.append(grupo.iloc[0]["id"])

    # --- 4. Contar resultado ---
    total_unicos = len(medicos_unicos)
    print(f"👨‍⚕️ Total de médicos únicos (con más casos por grupo): {total_unicos}")

    return total_unicos

def generar_resumen_repetidos(df, archivo_salida="resumen_repetidos.json"):
    """
    Genera un JSON resumido de nombres repetidos.
    
    Args:
        df (pd.DataFrame): DataFrame con columnas 'nombre_limpio', 'grupo_id' y 'id'
        archivo_salida (str): ruta del archivo JSON de salida
    """
    resumen = []

    # Contar cuántos usuarios hay por grupo
    grupo_counts = df.groupby('grupo_id').size()

    # Filtrar solo grupos con más de 1 usuario (repetidos)
    grupos_repetidos = grupo_counts[grupo_counts > 1].index

    for gid in grupos_repetidos:
        grupo = df[df['grupo_id'] == gid]
        resumen.append({
            "grupo": int(gid),
            "nombre_ejemplo": grupo['nombre_completo'].iloc[0],
            "cantidad": len(grupo),
            "ids": grupo['id'].tolist()
        })

    # Ordenar por cantidad descendente
    resumen.sort(key=lambda x: x['cantidad'], reverse=True)

    # Guardar JSON
    with open(archivo_salida, "w", encoding="utf-8") as f:
        json.dump(resumen, f, ensure_ascii=False, indent=2)

    print(f"✅ Archivo de resumen generado: {archivo_salida}")

def limpiar_texto(txt):
    if not txt:
        return ""
    txt = txt.lower()
    txt = re.sub(r"[^a-záéíóúüñ0-9 ]", "", txt)
    palabras = [p for p in txt.split() if p not in STOPWORDS]
    return " ".join(palabras).strip()

# --- CONEXIÓN Y CARGA ---
conn = pymysql.connect(**DB_CONFIG)
query = "SELECT * FROM medico WHERE activo = 1"
df = pd.read_sql(query, conn)
#conn.close()

# --- EJECUTAR UPDATE PARA MÉDICOS SIN CASOS ---
with conn.cursor() as cursor:
    update_sql = """
    UPDATE medico m
    SET m.activo = 0
    WHERE m.id IN (
        SELECT id FROM (
            SELECT m.id
            FROM medico m
            LEFT JOIN caso c ON m.id = c.medico
            WHERE c.medico IS NULL AND m.activo = 1
            LIMIT 5000
        ) t
    );
    """

    cursor.execute(update_sql)
    conn.commit()
    print(f"⚡ {cursor.rowcount} médicos inactivos actualizados")

# --- NORMALIZAR NOMBRES ---
df['nombre_completo'] = (df['nombre'].fillna('') + ' ' + 
                         df['app'].fillna('') + ' ' + 
                         df['apm'].fillna(''))
df['nombre_limpio'] = df['nombre_completo'].apply(limpiar_texto)
df['email_limpio'] = df['email'].fillna('').str.lower()

# --- AGRUPACIÓN DIFUSA OPTIMIZADA ---
# Creamos una lista para marcar si ya se asignó grupo
df['grupo_id'] = -1
grupo_counter = 1

for idx, row in df.iterrows():
    if df.at[idx, 'grupo_id'] != -1:
        continue  # ya está asignado a un grupo
    
    # Comparar con todos los demás
    choices = df[df['grupo_id'] == -1].copy()
    matches = process.extract(
        row['nombre_limpio'], 
        choices['nombre_limpio'].tolist(),  # rapidfuzz necesita lista
        scorer=fuzz.token_sort_ratio,
        score_cutoff=85,
        limit=None
    )

    # Asignar grupo a todos los que coinciden usando el índice real de pandas
    ids = [choices.index[i[2]] for i in matches]  # i[2] es el índice en la lista, index[i[2]] obtiene el índice real
    df.loc[ids, 'grupo_id'] = grupo_counter

    grupo_counter += 1

# --- DETERMINAR TIPO DE GRUPO ---
grupo_counts = df.groupby('grupo_id').size()
df['tipo_grupo'] = df['grupo_id'].apply(lambda x: 'repetido' if grupo_counts[x] > 1 else 'unico')

# --- CONVERTIR DATETIME A STR ---
for col in df.select_dtypes(include=['datetime64[ns]']).columns:
    df[col] = df[col].astype(str)

# --- GENERAR JSON POR GRUPO ---
resultado = []
for gid, grupo in df.groupby('grupo_id'):
    grupo_data = grupo.to_dict(orient='records')  # ahora ya no hay Timestamps
    resultado.append({
        "grupo": int(gid),
        "cantidad": len(grupo_data),
        "tipo": grupo_data[0]['tipo_grupo'],
        "usuarios": grupo_data
    })


# Ordenar grupos por tamaño descendente
resultado.sort(key=lambda x: x['cantidad'], reverse=True)

# Guardar JSON
with open("medicos_agrupados_opt.json", "w", encoding="utf-8") as f:
    json.dump(resultado, f, ensure_ascii=False, indent=2)

generar_resumen_repetidos(df, archivo_salida="resumen_repetidos.json")
contar_medicos_unicos(df)
consolidar_medicos(conn, df, archivo_salida="medicos_consolidados.json")
conn.close()

print("✅ Archivo 'medicos_agrupados_opt.json' generado con éxito")
