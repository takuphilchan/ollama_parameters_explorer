from flask import Flask, render_template, request, jsonify, Response
import requests
import json
import time

app = Flask(__name__)

# Ollama API configuration
OLLAMA_BASE_URL = "http://localhost:11434"

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/models')
def get_models():
    """Get available models from Ollama"""
    try:
        response = requests.get(f"{OLLAMA_BASE_URL}/api/tags")
        if response.status_code == 200:
            models = response.json().get('models', [])
            model_names = [model['name'] for model in models]
            return jsonify({
                'success': True,
                'models': model_names,
                'count': len(model_names)
            })
        else:
            return jsonify({
                'success': False,
                'error': f'Failed to fetch models: {response.status_code}',
                'models': [],
                'count': 0
            })
    except requests.exceptions.ConnectionError:
        return jsonify({
            'success': False,
            'error': 'Cannot connect to Ollama. Make sure Ollama is running on localhost:11434',
            'models': [],
            'count': 0
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'models': [],
            'count': 0
        })

@app.route('/api/chat', methods=['POST'])
def chat():
    """Send chat request to Ollama with parameters"""
    try:
        data = request.get_json()
        
        # Extract parameters
        model = data.get('model', 'llama2')
        prompt = data.get('prompt', '')
        stream = data.get('stream', False)
        
        # Build options object with parameters
        options = {}
        
        # Temperature (0.0 - 2.0)
        if 'temperature' in data:
            options['temperature'] = float(data['temperature'])
            
        # Top P (0.0 - 1.0)
        if 'top_p' in data:
            options['top_p'] = float(data['top_p'])
            
        # Top K (1 - 100)
        if 'top_k' in data:
            options['top_k'] = int(data['top_k'])
            
        # Repeat penalty (0.0 - 2.0)
        if 'repeat_penalty' in data:
            options['repeat_penalty'] = float(data['repeat_penalty'])
            
        # Context length (1 - 32768)
        if 'num_ctx' in data:
            options['num_ctx'] = int(data['num_ctx'])
            
        # Prediction length (1 - 2048)
        if 'num_predict' in data:
            options['num_predict'] = int(data['num_predict'])
            
        # Seed for reproducibility
        if 'seed' in data and data['seed'] != '':
            options['seed'] = int(data['seed'])
            
        # Mirostat settings
        if 'mirostat' in data:
            options['mirostat'] = int(data['mirostat'])
            if 'mirostat_tau' in data:
                options['mirostat_tau'] = float(data['mirostat_tau'])
            if 'mirostat_eta' in data:
                options['mirostat_eta'] = float(data['mirostat_eta'])
        
        # Build request payload
        payload = {
            'model': model,
            'prompt': prompt,
            'stream': stream,
            'options': options
        }
        
        if stream:
            return Response(
                stream_ollama_response(payload),
                mimetype='text/plain',
                headers={'Cache-Control': 'no-cache'}
            )
        else:
            response = requests.post(
                f"{OLLAMA_BASE_URL}/api/generate",
                json=payload,
                timeout=120
            )
            
            if response.status_code == 200:
                result = response.json()
                return jsonify({
                    'success': True,
                    'response': result.get('response', ''),
                    'model': model,
                    'options_used': options
                })
            else:
                return jsonify({
                    'success': False,
                    'error': f'Ollama API error: {response.status_code}',
                    'details': response.text
                })
                
    except requests.exceptions.ConnectionError:
        return jsonify({
            'success': False,
            'error': 'Cannot connect to Ollama. Make sure Ollama is running.'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })

def stream_ollama_response(payload):
    """Stream response from Ollama"""
    try:
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json=payload,
            stream=True,
            timeout=120
        )
        
        for line in response.iter_lines():
            if line:
                try:
                    data = json.loads(line.decode('utf-8'))
                    if 'response' in data:
                        yield f"data: {json.dumps({'token': data['response'], 'done': data.get('done', False)})}\n\n"
                    if data.get('done'):
                        break
                except json.JSONDecodeError:
                    continue
                    
    except Exception as e:
        yield f"data: {json.dumps({'error': str(e)})}\n\n"

@app.route('/api/health')
def health_check():
    """Check if Ollama is running"""
    try:
        response = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        return jsonify({
            'ollama_running': response.status_code == 200,
            'status': 'healthy' if response.status_code == 200 else 'unhealthy'
        })
    except:
        return jsonify({
            'ollama_running': False,
            'status': 'unhealthy'
        })

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)