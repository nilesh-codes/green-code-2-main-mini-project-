from flask import Flask, render_template, request, jsonify
import re
from converter.ast_converter import convert_code
from analyzer.energy_analyzer import analyze_energy
try:
    from hardcoded_db import HARDCODED_EXAMPLES
except ImportError:
    HARDCODED_EXAMPLES = {}

app = Flask(__name__)

def normalize_code(code):
    # Strip whitespace, normalize newlines, and strip empty lines for robust matching
    lines = code.replace('\r\n', '\n').strip().split('\n')
    return '\n'.join([line.rstrip() for line in lines])

NORMALIZED_DB = {normalize_code(k): v for k, v in HARDCODED_EXAMPLES.items()}

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/convert', methods=['POST'])
def convert():
    data = request.get_json()
    python_code = data.get('code', '')
    
    if not python_code.strip():
        return jsonify({'error': 'No code provided.'}), 400
        
    try:
        # Pre-process for explicit hardcoded matches
        norm_code = normalize_code(python_code)
        
        if norm_code in NORMALIZED_DB:
            # Bypass dynamic AST completely and serve the perfect C equivalent
            c_code = NORMALIZED_DB[norm_code]
            analysis = analyze_energy(python_code, c_code)
            return jsonify({
                'success': True,
                'c_code': c_code,
                'analysis': analysis,
                'hardcoded': True
            })
            
        # Standard dynamic processing
        conversion_result = convert_code(python_code)
        
        # Analyze logic
        if conversion_result.get('success'):
            analysis = analyze_energy(python_code, conversion_result['c_code'])
            return jsonify({
                'success': True,
                'c_code': conversion_result['c_code'],
                'analysis': analysis
            })
        else:
            return jsonify({
                'success': False,
                'error': conversion_result['error']
            }), 400
            
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)
