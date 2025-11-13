from flask import Flask, request, jsonify, Response
from flask_cors import CORS
from flasgger import Swagger
import jwt
import os
import requests

app = Flask(__name__)
CORS(app)

swagger_config = {
    "headers": [],
    "specs": [
        {
            "endpoint": 'apispec',
            "route": '/apispec.json',
            "rule_filter": lambda rule: True,
            "model_filter": lambda tag: True,
        }
    ],
    "static_url_path": "/flasgger_static",
    "swagger_ui": True,
    "specs_route": "/swagger/"
}

swagger_template = {
    "swagger": "2.0",
    "info": {
        "title": "Energy Management System - API Gateway",
        "description": "API Gateway for the Energy Management Microservices System",
        "version": "1.0.0"
    },
    "basePath": "/",
    "schemes": ["http", "https"],
}

swagger = Swagger(app, config=swagger_config, template=swagger_template)


app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'your-super-secret-key-change-this-in-production')

AUTH_SERVICE_URL = os.getenv('AUTH_SERVICE_URL', 'http://auth-service:5001')
USER_SERVICE_URL = os.getenv('USER_SERVICE_URL', 'http://user-service:5002')
DEVICE_SERVICE_URL = os.getenv('DEVICE_SERVICE_URL', 'http://device-service:5003')


def validate_token_via_auth_service(token):
    """Validate JWT token by calling Authentication Service"""
    try:
        
        headers = {'Authorization': token if token.startswith('Bearer ') else f'Bearer {token}'}
        
        response = requests.get(
            f"{AUTH_SERVICE_URL}/verify",
            headers=headers,
            timeout=5
        )
        
        if response.status_code == 200:
            data = response.json()
            return {
                'valid': True,
                'user_id': data['user']['id'],
                'username': data['user']['username'],
                'role': data['user']['role']
            }
        else:
            error_data = response.json()
            app.logger.error(f'Auth service validation failed: {error_data}')
            return {'valid': False, 'error': error_data.get('error', 'Invalid token')}
    except requests.exceptions.RequestException as e:
        app.logger.error(f'Auth service unavailable: {str(e)}')
        return {'valid': False, 'error': f'Auth service unavailable: {str(e)}'}


def validate_token_local(token):
    """Fallback: Validate JWT token locally"""
    try:
        if token.startswith('Bearer '):
            token = token[7:]
        data = jwt.decode(token, app.config['SECRET_KEY'], algorithms=['HS256'])
        return {
            'valid': True,
            'user_id': data['user_id'],
            'username': data['username'],
            'role': data['role']
        }
    except jwt.ExpiredSignatureError:
        app.logger.error('Token expired')
        return {'valid': False, 'error': 'Token has expired'}
    except jwt.InvalidTokenError as e:
        app.logger.error(f'Invalid token: {str(e)}')
        return {'valid': False, 'error': 'Invalid token'}


def validate_token(token):
    """
    Validate token using Authentication Service 
    Falls back to local validation if auth service is unavailable
    """
    result = validate_token_via_auth_service(token)
    

    if not result['valid'] and 'unavailable' in result.get('error', ''):
        app.logger.warning('Auth service unavailable, using local validation')
        result = validate_token_local(token)
    
    return result

def forward_request(service_url, path, method, headers=None, data=None, params=None):
    """Forward request to microservice"""
    url = f"{service_url}{path}"
    
    try:
        response = requests.request(
            method=method,
            url=url,
            headers=headers,
            json=data,
            params=params,
            timeout=30
        )
        return Response(
            response.content,
            status=response.status_code,
            headers=dict(response.headers)
        )
    except requests.exceptions.RequestException as e:
        app.logger.error(f'Service unavailable: {str(e)}')
        return jsonify({'error': f'Service unavailable: {str(e)}'}), 503


@app.route('/health', methods=['GET'])
def health():
    """
    Health check endpoint
    ---
    tags:
      - Health
    responses:
      200:
        description: Gateway is healthy
        schema:
          type: object
          properties:
            status:
              type: string
              example: healthy
            service:
              type: string
              example: api-gateway
            version:
              type: string
              example: 1.0.0
    """
    return jsonify({
        'status': 'healthy',
        'service': 'api-gateway',
        'version': '1.0.0'
    }), 200



@app.route('/auth/login', methods=['POST'])
def login():
    """
    User login (Public endpoint)
    ---
    tags:
      - Authentication
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          required:
            - username
            - password
          properties:
            username:
              type: string
              example: admin
            password:
              type: string
              example: admin123
    responses:
      200:
        description: Login successful
        schema:
          type: object
          properties:
            token:
              type: string
            user:
              type: object
      400:
        description: Missing credentials
      401:
        description: Invalid credentials
      503:
        description: Service unavailable
    """
    return forward_request(
        AUTH_SERVICE_URL,
        '/login',
        'POST',
        headers={'Content-Type': 'application/json'},
        data=request.get_json()
    )


@app.route('/users/users', methods=['GET'])
def get_users():
    """
    Get all users (Admin only)
    ---
    tags:
      - Users
    parameters:
      - name: Authorization
        in: header
        type: string
        required: true
        description: Bearer token (admin role required)
        example: Bearer eyJ0eXAiOiJKV1QiLCJhbGc...
    responses:
      200:
        description: List of users
        schema:
          type: array
          items:
            type: object
      401:
        description: Authentication required
      403:
        description: Admin access required
      503:
        description: Service unavailable
    """
    token = request.headers.get('Authorization')
    if not token:
        return jsonify({'error': 'Authentication required'}), 401
    
    user_info = validate_token(token)
    if not user_info['valid']:
        app.logger.error(f"Token validation failed: {user_info.get('error')}")
        return jsonify({'error': user_info.get('error', 'Invalid token')}), 401
    
    if user_info['role'] != 'admin':
        return jsonify({'error': 'Admin access required'}), 403
    
    return forward_request(
        USER_SERVICE_URL,
        '/users',
        'GET',
        headers={'Authorization': token}
    )

@app.route('/users/users/<int:user_id>', methods=['GET'])
def get_user(user_id):
    """
    Get user by ID
    ---
    tags:
      - Users
    parameters:
      - name: Authorization
        in: header
        type: string
        required: true
        description: Bearer token
      - name: user_id
        in: path
        type: integer
        required: true
        description: User ID
    responses:
      200:
        description: User details
      401:
        description: Authentication required
      403:
        description: Unauthorized access
      503:
        description: Service unavailable
    """
    token = request.headers.get('Authorization')
    if not token:
        return jsonify({'error': 'Authentication required'}), 401
    
    user_info = validate_token(token)
    if not user_info['valid']:
        return jsonify({'error': user_info.get('error', 'Invalid token')}), 401
    
    
    if user_info['role'] != 'admin' and user_info['user_id'] != user_id:
        return jsonify({'error': 'Unauthorized access'}), 403
    
    return forward_request(
        USER_SERVICE_URL,
        f'/users/{user_id}',
        'GET',
        headers={'Authorization': token}
    )

@app.route('/users/users', methods=['POST'])
def create_user():
    """
    Create new user (Admin only)
    ---
    tags:
      - Users
    parameters:
      - name: Authorization
        in: header
        type: string
        required: true
        description: Bearer token (admin role required)
      - name: body
        in: body
        required: true
        schema:
          type: object
          required:
            - username
            - password
          properties:
            username:
              type: string
            password:
              type: string
            email:
              type: string
            full_name:
              type: string
            role:
              type: string
              enum: [admin, client]
            phone:
              type: string
            address:
              type: string
    responses:
      201:
        description: User created successfully
      401:
        description: Authentication required
      403:
        description: Admin access required
      503:
        description: Service unavailable
    """
    token = request.headers.get('Authorization')
    if not token:
        return jsonify({'error': 'Authentication required'}), 401
    
    user_info = validate_token(token)
    if not user_info['valid']:
        return jsonify({'error': user_info.get('error', 'Invalid token')}), 401
    
    if user_info['role'] != 'admin':
        return jsonify({'error': 'Admin access required'}), 403
    
    return forward_request(
        USER_SERVICE_URL,
        '/users',
        'POST',
        headers={
            'Authorization': token,
            'Content-Type': 'application/json'
        },
        data=request.get_json()
    )

@app.route('/users/users/<int:user_id>', methods=['PUT'])
def update_user(user_id):
    """
    Update user (Admin only)
    ---
    tags:
      - Users
    parameters:
      - name: Authorization
        in: header
        type: string
        required: true
        description: Bearer token (admin role required)
      - name: user_id
        in: path
        type: integer
        required: true
      - name: body
        in: body
        required: true
        schema:
          type: object
    responses:
      200:
        description: User updated successfully
      401:
        description: Authentication required
      403:
        description: Admin access required
      503:
        description: Service unavailable
    """
    token = request.headers.get('Authorization')
    if not token:
        return jsonify({'error': 'Authentication required'}), 401
    
    user_info = validate_token(token)
    if not user_info['valid']:
        return jsonify({'error': user_info.get('error', 'Invalid token')}), 401
    
    if user_info['role'] != 'admin':
        return jsonify({'error': 'Admin access required'}), 403
    
    return forward_request(
        USER_SERVICE_URL,
        f'/users/{user_id}',
        'PUT',
        headers={
            'Authorization': token,
            'Content-Type': 'application/json'
        },
        data=request.get_json()
    )

@app.route('/users/users/<int:user_id>', methods=['DELETE'])
def delete_user(user_id):
    """
    Delete user (Admin only)
    ---
    tags:
      - Users
    parameters:
      - name: Authorization
        in: header
        type: string
        required: true
        description: Bearer token (admin role required)
      - name: user_id
        in: path
        type: integer
        required: true
    responses:
      200:
        description: User deleted successfully
      401:
        description: Authentication required
      403:
        description: Admin access required
      503:
        description: Service unavailable
    """
    token = request.headers.get('Authorization')
    if not token:
        return jsonify({'error': 'Authentication required'}), 401
    
    user_info = validate_token(token)
    if not user_info['valid']:
        app.logger.error(f"Delete user - token validation failed: {user_info.get('error')}")
        return jsonify({'error': user_info.get('error', 'Invalid token')}), 401
    
    if user_info['role'] != 'admin':
        return jsonify({'error': 'Admin access required'}), 403
    
    return forward_request(
        USER_SERVICE_URL,
        f'/users/{user_id}',
        'DELETE',
        headers={'Authorization': token}
    )


@app.route('/devices/devices', methods=['GET'])
def get_devices():
    """
    Get devices (Protected)
    ---
    tags:
      - Devices
    parameters:
      - name: Authorization
        in: header
        type: string
        required: true
        description: Bearer token
      - name: user_id
        in: query
        type: integer
        required: false
        description: Filter by user ID (admin only)
    responses:
      200:
        description: List of devices
        schema:
          type: array
          items:
            type: object
      401:
        description: Authentication required
      503:
        description: Service unavailable
    """
    token = request.headers.get('Authorization')
    if not token:
        return jsonify({'error': 'Authentication required'}), 401
    
    user_info = validate_token(token)
    if not user_info['valid']:
        return jsonify({'error': user_info.get('error', 'Invalid token')}), 401
    
    return forward_request(
        DEVICE_SERVICE_URL,
        '/devices',
        'GET',
        headers={'Authorization': token},
        params=request.args
    )

@app.route('/devices/devices/<int:device_id>', methods=['GET'])
def get_device(device_id):
    """
    Get device by ID (Protected)
    ---
    tags:
      - Devices
    parameters:
      - name: Authorization
        in: header
        type: string
        required: true
        description: Bearer token
      - name: device_id
        in: path
        type: integer
        required: true
    responses:
      200:
        description: Device details
      401:
        description: Authentication required
      403:
        description: Unauthorized access
      503:
        description: Service unavailable
    """
    token = request.headers.get('Authorization')
    if not token:
        return jsonify({'error': 'Authentication required'}), 401
    
    user_info = validate_token(token)
    if not user_info['valid']:
        return jsonify({'error': user_info.get('error', 'Invalid token')}), 401
    
    return forward_request(
        DEVICE_SERVICE_URL,
        f'/devices/{device_id}',
        'GET',
        headers={'Authorization': token}
    )

@app.route('/devices/devices', methods=['POST'])
def create_device():
    """
    Create device (Admin only)
    ---
    tags:
      - Devices
    parameters:
      - name: Authorization
        in: header
        type: string
        required: true
        description: Bearer token (admin role required)
      - name: body
        in: body
        required: true
        schema:
          type: object
          required:
            - name
            - max_consumption
          properties:
            name:
              type: string
            description:
              type: string
            max_consumption:
              type: number
            address:
              type: string
            user_id:
              type: integer
    responses:
      201:
        description: Device created successfully
      401:
        description: Authentication required
      403:
        description: Admin access required
      503:
        description: Service unavailable
    """
    token = request.headers.get('Authorization')
    if not token:
        return jsonify({'error': 'Authentication required'}), 401
    
    user_info = validate_token(token)
    if not user_info['valid']:
        return jsonify({'error': user_info.get('error', 'Invalid token')}), 401
    
    if user_info['role'] != 'admin':
        return jsonify({'error': 'Admin access required'}), 403
    
    return forward_request(
        DEVICE_SERVICE_URL,
        '/devices',
        'POST',
        headers={
            'Authorization': token,
            'Content-Type': 'application/json'
        },
        data=request.get_json()
    )

@app.route('/devices/devices/<int:device_id>', methods=['PUT'])
def update_device(device_id):
    """
    Update device (Admin only)
    ---
    tags:
      - Devices
    parameters:
      - name: Authorization
        in: header
        type: string
        required: true
        description: Bearer token (admin role required)
      - name: device_id
        in: path
        type: integer
        required: true
      - name: body
        in: body
        required: true
        schema:
          type: object
    responses:
      200:
        description: Device updated successfully
      401:
        description: Authentication required
      403:
        description: Admin access required
      503:
        description: Service unavailable
    """
    token = request.headers.get('Authorization')
    if not token:
        return jsonify({'error': 'Authentication required'}), 401
    
    user_info = validate_token(token)
    if not user_info['valid']:
        return jsonify({'error': user_info.get('error', 'Invalid token')}), 401
    
    if user_info['role'] != 'admin':
        return jsonify({'error': 'Admin access required'}), 403
    
    return forward_request(
        DEVICE_SERVICE_URL,
        f'/devices/{device_id}',
        'PUT',
        headers={
            'Authorization': token,
            'Content-Type': 'application/json'
        },
        data=request.get_json()
    )

@app.route('/devices/devices/<int:device_id>', methods=['DELETE'])
def delete_device(device_id):
    """
    Delete device (Admin only)
    ---
    tags:
      - Devices
    parameters:
      - name: Authorization
        in: header
        type: string
        required: true
        description: Bearer token (admin role required)
      - name: device_id
        in: path
        type: integer
        required: true
    responses:
      200:
        description: Device deleted successfully
      401:
        description: Authentication required
      403:
        description: Admin access required
      503:
        description: Service unavailable
    """
    token = request.headers.get('Authorization')
    if not token:
        return jsonify({'error': 'Authentication required'}), 401
    
    user_info = validate_token(token)
    if not user_info['valid']:
        app.logger.error(f"Delete device - token validation failed: {user_info.get('error')}")
        return jsonify({'error': user_info.get('error', 'Invalid token')}), 401
    
    if user_info['role'] != 'admin':
        return jsonify({'error': 'Admin access required'}), 403
    
    return forward_request(
        DEVICE_SERVICE_URL,
        f'/devices/{device_id}',
        'DELETE',
        headers={'Authorization': token}
    )


@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def catch_all(path):
    """
    Catch-all route for undefined endpoints
    ---
    tags:
      - Error Handling
    responses:
      404:
        description: Route not found
    """
    return jsonify({'error': 'Route not found'}), 404

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)