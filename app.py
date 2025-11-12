from flask import Flask, jsonify, request
import pandas as pd
import numpy as np
import json

app = Flask(__name__)

# Función para sanitizar y cargar students4.csv
def cargar_students4():
    df = pd.read_csv('students4.csv')
    
    # Limpiar datos
    # 1. Eliminar duplicados
    df = df.drop_duplicates()
    
    # 2. Normalizar Sexo a mayúsculas
    df['Sexo'] = df['Sexo'].str.upper()
    
    # 3. Convertir Edad a numérico (valores inválidos se vuelven NaN)
    df['Edad'] = pd.to_numeric(df['Edad'], errors='coerce')
    
    # 4. Limpiar Calificacion
    df['Calificacion'] = pd.to_numeric(df['Calificacion'], errors='coerce')
    
    # 5. Rellenar valores faltantes
    df['Apellido'] = df['Apellido'].fillna('Sin Apellido')
    df['Edad'] = df['Edad'].fillna(0).astype(int)
    df['Calificacion'] = df['Calificacion'].fillna(0).astype(int)
    
    return df

# Función para cargar students5.json
def cargar_students5():
    with open('students5.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
    return pd.DataFrame(data)

# Combinar ambos datasets
def obtener_datos_completos():
    df4 = cargar_students4()
    df5 = cargar_students5()
    
    # Normalizar apellidos para el merge (eliminar acentos y capitalizar)
    df4['Apellido_norm'] = df4['Apellido'].str.normalize('NFKD').str.encode('ascii', errors='ignore').str.decode('utf-8').str.title()
    df5['Apellido_norm'] = df5['Apellido'].str.normalize('NFKD').str.encode('ascii', errors='ignore').str.decode('utf-8').str.title()
    
    # Merge por Nombre y Apellido normalizado
    df_completo = pd.merge(df4, df5, on=['Nombre', 'Apellido_norm'], how='left', suffixes=('', '_extra'))
    
    # Usar Apellido del df4 y eliminar columnas duplicadas
    if 'Apellido_extra' in df_completo.columns:
        df_completo = df_completo.drop(columns=['Apellido_extra'])
    df_completo = df_completo.drop(columns=['Apellido_norm'])
    
    # Asegurarse de que las columnas existen
    if 'PuntosExtra' not in df_completo.columns:
        df_completo['PuntosExtra'] = 0
    if 'Grupo' not in df_completo.columns:
        df_completo['Grupo'] = 'Sin Grupo'
    
    df_completo['PuntosExtra'] = df_completo['PuntosExtra'].fillna(0).astype(int)
    df_completo['Grupo'] = df_completo['Grupo'].fillna('Sin Grupo')
    
    return df_completo

# ENDPOINTS

@app.route('/')
def home():
    return jsonify({
        "mensaje": "API de Estudiantes",
        "endpoints": {
            "/estudiantes": "GET - Ver todos los estudiantes",
            "/estudiantes/<nombre>": "GET - Buscar estudiante por nombre",
            "/calificaciones": "GET - Ver todas las calificaciones",
            "/calificaciones/promedio": "GET - Calcular promedio general",
            "/calificaciones/<nombre>": "GET - Ver calificación de un estudiante",
            "/grupos": "GET - Ver grupos disponibles",
            "/grupos/<grupo>": "GET - Ver estudiantes de un grupo",
            "/puntos-extra/agregar": "POST - Agregar puntos extra (JSON: {nombre, apellido, puntos})",
            "/estadisticas": "GET - Ver estadísticas generales"
        }
    })

@app.route('/estudiantes', methods=['GET'])
def obtener_estudiantes():
    df = obtener_datos_completos()
    return jsonify(df.to_dict(orient='records'))

@app.route('/estudiantes/<nombre>', methods=['GET'])
def buscar_estudiante(nombre):
    df = obtener_datos_completos()
    resultado = df[df['Nombre'].str.lower() == nombre.lower()]
    
    if resultado.empty:
        return jsonify({"error": "Estudiante no encontrado"}), 404
    
    return jsonify(resultado.to_dict(orient='records'))

@app.route('/calificaciones', methods=['GET'])
def obtener_calificaciones():
    df = obtener_datos_completos()
    califs = df[['Nombre', 'Apellido', 'Calificacion', 'PuntosExtra']].copy()
    califs['CalificacionFinal'] = califs['Calificacion'] + califs['PuntosExtra']
    return jsonify(califs.to_dict(orient='records'))

@app.route('/calificaciones/promedio', methods=['GET'])
def promedio_calificaciones():
    df = obtener_datos_completos()
    promedio = df['Calificacion'].mean()
    return jsonify({
        "promedio": round(promedio, 2),
        "total_estudiantes": len(df)
    })

@app.route('/calificaciones/<nombre>', methods=['GET'])
def calificacion_estudiante(nombre):
    df = obtener_datos_completos()
    resultado = df[df['Nombre'].str.lower() == nombre.lower()]
    
    if resultado.empty:
        return jsonify({"error": "Estudiante no encontrado"}), 404
    
    estudiante = resultado.iloc[0]
    return jsonify({
        "nombre": estudiante['Nombre'],
        "apellido": estudiante['Apellido'],
        "calificacion_base": int(estudiante['Calificacion']),
        "puntos_extra": int(estudiante['PuntosExtra']),
        "calificacion_final": int(estudiante['Calificacion'] + estudiante['PuntosExtra'])
    })

@app.route('/grupos', methods=['GET'])
def obtener_grupos():
    df = obtener_datos_completos()
    grupos = df['Grupo'].unique().tolist()
    return jsonify({"grupos": grupos})

@app.route('/grupos/<grupo>', methods=['GET'])
def estudiantes_por_grupo(grupo):
    df = obtener_datos_completos()
    resultado = df[df['Grupo'] == grupo.upper()]
    
    if resultado.empty:
        return jsonify({"error": "Grupo no encontrado"}), 404
    
    return jsonify(resultado.to_dict(orient='records'))

@app.route('/puntos-extra/agregar', methods=['POST'])
def agregar_puntos_extra():
    data = request.get_json()
    
    if not data or 'nombre' not in data or 'apellido' not in data or 'puntos' not in data:
        return jsonify({"error": "Datos incompletos. Necesitas: nombre, apellido, puntos"}), 400
    
    # Cargar el archivo JSON
    with open('students5.json', 'r', encoding='utf-8') as f:
        estudiantes = json.load(f)
    
    # Buscar y actualizar
    encontrado = False
    for est in estudiantes:
        if est['Nombre'].lower() == data['nombre'].lower() and \
           est['Apellido'].lower() == data['apellido'].lower():
            est['PuntosExtra'] += int(data['puntos'])
            encontrado = True
            break
    
    if not encontrado:
        return jsonify({"error": "Estudiante no encontrado"}), 404
    
    # Guardar cambios
    with open('students5.json', 'w', encoding='utf-8') as f:
        json.dump(estudiantes, f, indent=4, ensure_ascii=False)
    
    return jsonify({"mensaje": "Puntos extra agregados exitosamente"})

@app.route('/estadisticas', methods=['GET'])
def obtener_estadisticas():
    df = obtener_datos_completos()
    
    return jsonify({
        "total_estudiantes": len(df),
        "promedio_calificaciones": round(df['Calificacion'].mean(), 2),
        "calificacion_maxima": int(df['Calificacion'].max()),
        "calificacion_minima": int(df['Calificacion'].min()),
        "promedio_edad": round(df[df['Edad'] > 0]['Edad'].mean(), 2),
        "distribucion_sexo": df['Sexo'].value_counts().to_dict(),
        "total_grupos": len(df['Grupo'].unique())
    })

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)