from flask import Flask, request, jsonify
from flask_cors import CORS
import numpy as np
import logging
from logging.handlers import RotatingFileHandler
import os
from datetime import datetime

app = Flask(__name__)
CORS(app)

# Configuración de logging para debuggear
def setup_logging():
    """Configura el sistema de logging con múltiples niveles"""
    
    # Crear directorio de logs si no existe
    if not os.path.exists('logs'):
        os.makedirs('logs')
    
    # Formato del log
    log_format = logging.Formatter(
        '[%(asctime)s] %(levelname)s in %(module)s: %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Handler para archivo (rotativo)
    file_handler = RotatingFileHandler(
        'logs/markov_app.log',
        maxBytes=10240000,  # 10MB
        backupCount=10
    )
    file_handler.setFormatter(log_format)
    file_handler.setLevel(logging.DEBUG)
    
    # Handler para consola
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(log_format)
    console_handler.setLevel(logging.INFO)
    
    # Configurar el logger de la aplicación
    app.logger.addHandler(file_handler)
    app.logger.addHandler(console_handler)
    app.logger.setLevel(logging.DEBUG)
    
    app.logger.info('='*60)
    app.logger.info('Aplicación iniciada')
    app.logger.info('='*60)

setup_logging()

def calcular_multiplicacion_detallada(matrix_p, vector_v):
    """
    Calcula P^T × v (matriz transpuesta por vector columna) para cadenas de Markov
    
    Returns:
        dict con resultado y detalles de operaciones
    """
    # PASO 0: Transponer la matriz P
    matrix_p_t = matrix_p.T
    n_rows, n_cols = matrix_p_t.shape
    
    operations = []
    sums = []
    result = []
    
    for i in range(n_rows):
        row_operations = []
        row_terms = []
        
        # MANEJO ROBUSTO: detectar si vector_v es 1D o 2D
        for j in range(n_cols):
            if hasattr(vector_v, 'ndim') and vector_v.ndim == 2:
                vector_value = float(vector_v[j][0])
            elif hasattr(vector_v, 'ndim') and vector_v.ndim == 1:
                vector_value = float(vector_v[j])
            elif isinstance(vector_v, list) and isinstance(vector_v[0], list):
                vector_value = float(vector_v[j][0])
            else:
                vector_value = float(vector_v[j])
            
            matrix_value = float(matrix_p_t[i][j])
            product = matrix_value * vector_value
            
            multiplication = {
                'matrix_value': matrix_value,
                'vector_value': vector_value,
                'product': product,
                'expression': f"{matrix_value:.4f} × {vector_value:.4f}"
            }
            row_operations.append(multiplication)
            row_terms.append(product)
        
        row_sum = sum(row_terms)
        
        # Crear expresión para logging
        expr_parts = []
        for j in range(n_cols):
            if hasattr(vector_v, 'ndim') and vector_v.ndim == 2:
                val = float(vector_v[j][0])
            elif hasattr(vector_v, 'ndim') and vector_v.ndim == 1:
                val = float(vector_v[j])
            else:
                val = float(vector_v[j])
            expr_parts.append(f"{matrix_p_t[i][j]:.4f} × {val:.4f}")
        
        operations.append({
            'row': i,
            'multiplications': row_operations,
            'expression': ' + '.join(expr_parts)
        })
        
        sums.append({
            'row': i,
            'terms': row_terms,
            'expression': ' + '.join([f"{term:.4f}" for term in row_terms]),
            'total': row_sum
        })
        
        result.append(row_sum)
    
    return {
        'result': result,
        'operations': operations,
        'sums': sums,
        'matrix_transposed': matrix_p_t.tolist()
    }

def formatear_paso_detallado(step_number, matrix_p, vector_v, detail):    
    log_text = f"\n{'='*70}\n"
    log_text += f"PASO {step_number}\n"
    log_text += f"{'='*70}\n\n"
    
    log_text += "0. TRANSPOSICIÓN DE MATRIZ P:\n"
    log_text += "-" * 70 + "\n"
    log_text += "Matriz P original:\n"
    for row in matrix_p:
        log_text += "  [" + " ".join([f"{x:8.4f}" for x in row]) + "]\n"
    
    log_text += "\nMatriz P^T (transpuesta):\n"
    matrix_p_t = np.array(detail['matrix_transposed'])
    for row in matrix_p_t:
        log_text += "  [" + " ".join([f"{x:8.4f}" for x in row]) + "]\n"
    
    log_text += "\nVector v (columna):\n"
    # Manejo robusto para vector
    if hasattr(vector_v, 'ndim'):
        if vector_v.ndim == 1:
            for val in vector_v:
                log_text += f"  [{val:8.4f}]\n"
        else:
            for val in vector_v:
                log_text += f"  [{val[0]:8.4f}]\n"
    else:
        for val in vector_v:
            log_text += f"  [{val:8.4f}]\n"
    
    log_text += "\n1. MULTIPLICACIÓN P^T × v (fila por columna):\n"
    log_text += "-" * 70 + "\n"
    
    for op in detail['operations']:
        log_text += f"Fila {op['row']}: {op['expression']}\n"
    
    log_text += "\n2. SUMANDO PRODUCTOS:\n"
    log_text += "-" * 70 + "\n"
    
    for s in detail['sums']:
        log_text += f"Fila {s['row']}: {s['expression']} = {s['total']:.6f}\n"
    
    log_text += "\n3. RESULTADO (nuevo vector de distribución):\n"
    log_text += "-" * 70 + "\n"
    for i, val in enumerate(detail['result']):
        log_text += f"  v[{i}] = {val:.6f}\n"
    log_text += f"\nSuma total (debe ser 1.0): {sum(detail['result']):.6f}\n"
    
    return log_text


@app.before_request
def log_request_info():
    """Log de cada petición entrante"""
    app.logger.info(f'Nueva petición: {request.method} {request.path}')
    app.logger.debug(f'Headers: {dict(request.headers)}')
    if request.is_json:
        app.logger.debug(f'Body JSON: {request.json}')

@app.after_request
def log_response_info(response):
    """Log de cada respuesta saliente"""
    app.logger.info(f'Respuesta: {response.status_code}')
    return response

@app.route('/health', methods=['GET'])
def health_check():
    """Endpoint para verificar que el servidor está funcionando"""
    app.logger.info('Health check solicitado')
    return jsonify({
        'status': 'ok',
        'timestamp': datetime.now().isoformat(),
        'message': 'Backend funcionando correctamente'
    })

@app.route('/calcular', methods=['POST'])
def calcular():
    """
    Endpoint principal para calcular multiplicaciones de matriz
    """
    try:
        app.logger.info('Iniciando cálculo de multiplicaciones')
        
        # Obtener datos del request
        data = request.json
        app.logger.debug(f'Datos recibidos: {data}')
        
        if not data:
            app.logger.error('No se recibieron datos JSON')
            return jsonify({'error': 'No se proporcionaron datos'}), 400
        
        # Validar campos requeridos
        required_fields = ['matrix_p', 'vector_v', 'steps']
        for field in required_fields:
            if field not in data:
                app.logger.error(f'Campo faltante: {field}')
                return jsonify({'error': f'Falta el campo: {field}'}), 400
        
        # Convertir a arrays de numpy
        matrix_p = np.array(data['matrix_p'], dtype=float)
        vector_v = np.array(data['vector_v'], dtype=float)
        steps = int(data['steps'])

        # Validar que sea vector 1D
        if vector_v.ndim != 1:
            return jsonify({'error': 'Vector debe ser 1-dimensional'}), 400
        
        app.logger.info(f'Matriz P dimensiones: {matrix_p.shape}')
        app.logger.info(f'Vector V dimensiones: {vector_v.shape}')
        app.logger.info(f'Número de pasos: {steps}')
        
        app.logger.debug(f'Matriz P:\n{matrix_p}')
        app.logger.debug(f'Vector V:\n{vector_v}')
        
        # Validar dimensiones para multiplicación v × P
        if matrix_p.shape[0] != vector_v.shape[0]:
            error_msg = f'Dimensiones incompatibles: vector {vector_v.shape} vs matriz {matrix_p.shape}'
            app.logger.error(error_msg)
            return jsonify({'error': error_msg}), 400
        
        if steps < 1:
            error_msg = 'El número de pasos debe ser mayor a 0'
            app.logger.error(error_msg)
            return jsonify({'error': error_msg}), 400
        
        # Realizar multiplicaciones sucesivas
        current_vector = vector_v.copy()  
        intermediate_steps = []
        
        app.logger.info('Iniciando multiplicaciones sucesivas')
        app.logger.debug(f'Estado inicial:\n{current_vector}')
        
        for i in range(steps):
            app.logger.info(f'\n>>> Calculando paso {i+1}/{steps} <<<')
            
            detail = calcular_multiplicacion_detallada(matrix_p, current_vector)
            
            log_text = formatear_paso_detallado(i+1, matrix_p, current_vector, detail)
            app.logger.info(log_text)
            
            step_data = {
                'step': i + 1,
                'input_vector': current_vector.tolist(),  
                'operations': detail['operations'],
                'sums': detail['sums'],
                'result': detail['result']  
            }
            intermediate_steps.append(step_data)
            
            current_vector = current_vector @ matrix_p
        
        app.logger.info('✓ Cálculo completado exitosamente')
        
        response_data = {
            'success': True,
            'final_result': current_vector.tolist(),  # Usar current_vector actualizado
            'intermediate_steps': intermediate_steps,
            'total_steps': steps,
            'input_dimensions': {
                'matrix_p': list(matrix_p.shape),
                'vector_v': list(vector_v.shape)
            }
        }
        
        app.logger.debug(f'Respuesta generada: {response_data}')
        
        return jsonify(response_data), 200
    
    except ValueError as e:
        error_msg = f'Error en los valores: {str(e)}'
        app.logger.error(error_msg)
        return jsonify({'error': error_msg}), 400
    
    except np.linalg.LinAlgError as e:
        error_msg = f'Error en operación matricial: {str(e)}'
        app.logger.error(error_msg)
        return jsonify({'error': error_msg}), 400
    
    except Exception as e:
        error_msg = f'Error inesperado: {str(e)}'
        app.logger.exception(error_msg)
        return jsonify({'error': error_msg}), 500

@app.route('/validar', methods=['POST'])
def validar_matriz():
    """
    Endpoint para validar si una matriz es válida para cadenas de Markov
    (cada fila debe sumar 1)
    """
    try:
        app.logger.info('Validando matriz de transición')
        
        data = request.json
        if 'matrix_p' not in data:
            return jsonify({'error': 'Falta el campo matrix_p'}), 400
        
        matrix_p = np.array(data['matrix_p'], dtype=float)
        app.logger.debug(f'Matriz a validar:\n{matrix_p}')
        
        # Verificar que cada fila sume 1 (con tolerancia)
        row_sums = matrix_p.sum(axis=1)
        app.logger.debug(f'Suma de filas: {row_sums}')
        
        is_valid = np.allclose(row_sums, 1.0, atol=1e-6)
        
        if is_valid:
            app.logger.info('✓ Matriz válida para cadenas de Markov')
        else:
            app.logger.warning('✗ Matriz NO válida para cadenas de Markov')
        
        return jsonify({
            'is_valid': bool(is_valid),
            'row_sums': row_sums.tolist(),
            'message': 'Matriz válida' if is_valid else 'Las filas deben sumar 1'
        })
    
    except Exception as e:
        app.logger.exception(f'Error validando matriz: {str(e)}')
        return jsonify({'error': str(e)}), 500

@app.errorhandler(404)
def not_found(error):
    app.logger.warning(f'Ruta no encontrada: {request.path}')
    return jsonify({'error': 'Endpoint no encontrado'}), 404

@app.errorhandler(500)
def internal_error(error):
    app.logger.error(f'Error interno del servidor: {error}')
    return jsonify({'error': 'Error interno del servidor'}), 500

if __name__ == '__main__':
    app.logger.info('Iniciando servidor Flask en modo DEBUG')
    app.logger.info('Puerto: 5000')
    app.logger.info('Host: 0.0.0.0')
    app.run(debug=True, host='0.0.0.0', port=5000)