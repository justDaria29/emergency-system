from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from flasgger import Swagger
import os
import datetime
import requests
import jwt
from functools import wraps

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

swagger = Swagger(app, config=swagger_config)


database_uri = os.getenv('DATABASE_URI')
if database_uri:
    app.config['SQLALCHEMY_DATABASE_URI'] = database_uri
else:
    app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:password@localhost:3308/user_db'

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'your-secret-key-change-in-production')

DEVICE_SERVICE_URL = os.getenv('DEVICE_SERVICE_URL', 'http://localhost:5003')
AUTH_SERVICE_URL = os.getenv('AUTH_SERVICE_URL', 'http://localhost:5001')

db = SQLAlchemy(app)


class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True)
    full_name = db.Column(db.String(120))
    role = db.Column(db.String(20), nullable=False, default='client')
    phone = db.Column(db.String(20))
    address = db.Column(db.String(255))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'full_name': self.full_name,
            'role': self.role,
            'phone': self.phone,
            'address': self.address,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }


def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization')
        
        if not token:
            return jsonify({'error': 'Token is missing'}), 401
        
        try:
            if token.startswith('Bearer '):
                token = token[7:]
            data = jwt.decode(token, app.config['SECRET_KEY'], algorithms=['HS256'])
            current_user_id = data['user_id']
            current_role = data['role']
            current_username = data['username']
        except jwt.ExpiredSignatureError:
            return jsonify({'error': 'Token has expired'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'error': 'Invalid token'}), 401
        
        return f(current_user_id, current_role, current_username, *args, **kwargs)
    
    return decorated

def admin_required(f):
    @wraps(f)
    @token_required
    def decorated(current_user_id, current_role, current_username, *args, **kwargs):
        if current_role != 'admin':
            return jsonify({'error': 'Admin access required'}), 403
        return f(current_user_id, current_role, current_username, *args, **kwargs)
    return decorated


@app.route('/health', methods=['GET'])
def health():
    """
    Health check endpoint
    ---
    tags:
      - Health
    responses:
      200:
        description: Service is healthy
        schema:
          type: object
          properties:
            status:
              type: string
              example: healthy
            service:
              type: string
              example: user-service
    """
    return jsonify({'status': 'healthy', 'service': 'user-service'}), 200

@app.route('/users', methods=['GET'])
@admin_required
def get_users(current_user_id, current_role, current_username):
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
        description: List of all users
        schema:
          type: array
          items:
            type: object
            properties:
              id:
                type: integer
              username:
                type: string
              email:
                type: string
              full_name:
                type: string
              role:
                type: string
              phone:
                type: string
              address:
                type: string
              is_active:
                type: boolean
              created_at:
                type: string
              updated_at:
                type: string
      401:
        description: Unauthorized - Invalid or missing token
      403:
        description: Forbidden - Admin access required
    """
    users = User.query.all()
    return jsonify([user.to_dict() for user in users]), 200

@app.route('/users/<int:user_id>', methods=['GET'])
@token_required
def get_user(current_user_id, current_role, current_username, user_id):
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
        schema:
          type: object
          properties:
            id:
              type: integer
            username:
              type: string
            email:
              type: string
            full_name:
              type: string
            role:
              type: string
            phone:
              type: string
            address:
              type: string
            is_active:
              type: boolean
            created_at:
              type: string
            updated_at:
              type: string
      403:
        description: Forbidden - Can only view own profile unless admin
      404:
        description: User not found
    """
    if current_role != 'admin' and current_user_id != user_id:
        return jsonify({'error': 'Unauthorized access'}), 403
    
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    return jsonify(user.to_dict()), 200

@app.route('/users', methods=['POST'])
@admin_required
def create_user(current_user_id, current_role, current_username):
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
              example: john_doe
            password:
              type: string
              example: securepass123
            email:
              type: string
              example: john@example.com
            full_name:
              type: string
              example: John Doe
            role:
              type: string
              enum: [admin, client]
              example: client
            phone:
              type: string
              example: +1234567890
            address:
              type: string
              example: 123 Main St, City
            is_active:
              type: boolean
              example: true
    responses:
      201:
        description: User created successfully
        schema:
          type: object
          properties:
            message:
              type: string
            user:
              type: object
      400:
        description: Bad request - Missing required fields
      403:
        description: Forbidden - Admin access required
      409:
        description: Conflict - Username or email already exists
    """
    data = request.get_json()
    
    if not data or not data.get('username'):
        return jsonify({'error': 'Username is required'}), 400
    
    if not data.get('password'):
        return jsonify({'error': 'Password is required'}), 400
    
    if User.query.filter_by(username=data['username']).first():
        return jsonify({'error': 'Username already exists'}), 409
    
    if data.get('email') and User.query.filter_by(email=data['email']).first():
        return jsonify({'error': 'Email already exists'}), 409
    
    user = User(
        username=data['username'],
        email=data.get('email'),
        full_name=data.get('full_name'),
        role=data.get('role', 'client'),
        phone=data.get('phone'),
        address=data.get('address'),
        is_active=data.get('is_active', True)
    )
    
    try:
        db.session.add(user)
        db.session.commit()
        
       
        try:
            response = requests.post(
                f'{DEVICE_SERVICE_URL}/users/sync',
                json={'id': user.id, 'username': user.username},
                timeout=5
            )
            if response.status_code not in [200, 201]:
                app.logger.error(f'Failed to sync user to device service: {response.text}')
        except Exception as sync_error:
            app.logger.error(f'Failed to sync user to device service: {sync_error}')
        
        
        try:
            auth_response = requests.post(
                f'{AUTH_SERVICE_URL}/credentials/sync',
                json={
                    'id': user.id,
                    'username': user.username,
                    'password': data['password'],
                    'role': user.role
                },
                timeout=5
            )
            if auth_response.status_code not in [200, 201]:
                app.logger.error(f'Failed to sync credentials: {auth_response.text}')
        except Exception as sync_error:
            app.logger.error(f'Failed to sync with auth service: {sync_error}')
        
        return jsonify({'message': 'User created successfully', 'user': user.to_dict()}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/users/<int:user_id>', methods=['PUT'])
@admin_required
def update_user(current_user_id, current_role, current_username, user_id):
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
        description: User ID
      - name: body
        in: body
        required: true
        schema:
          type: object
          properties:
            username:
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
            is_active:
              type: boolean
    responses:
      200:
        description: User updated successfully
      403:
        description: Forbidden - Admin access required
      404:
        description: User not found
      409:
        description: Conflict - Username or email already exists
    """
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    data = request.get_json()
    old_username = user.username
    

    if data.get('username') and data['username'] != user.username:
        if User.query.filter_by(username=data['username']).first():
            return jsonify({'error': 'Username already exists'}), 409
    
    
    if data.get('email') and data['email'] != user.email:
        if User.query.filter_by(email=data['email']).first():
            return jsonify({'error': 'Email already exists'}), 409
    
  
    username_changed = False
    if 'username' in data and data['username'] != old_username:
        user.username = data['username']
        username_changed = True
    if 'email' in data:
        user.email = data['email']
    if 'full_name' in data:
        user.full_name = data['full_name']
    if 'role' in data:
        user.role = data['role']
    if 'phone' in data:
        user.phone = data['phone']
    if 'address' in data:
        user.address = data['address']
    if 'is_active' in data:
        user.is_active = data['is_active']
    
    try:
        db.session.commit()
        
        
        if username_changed:
            try:
                requests.put(
                    f'{DEVICE_SERVICE_URL}/users/sync/{user.id}',
                    json={'username': user.username},
                    timeout=5
                )
            except Exception as sync_error:
                app.logger.warning(f'Failed to sync user update to device service: {sync_error}')
        
        return jsonify({'message': 'User updated successfully', 'user': user.to_dict()}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/users/<int:user_id>', methods=['DELETE'])
@admin_required
def delete_user(current_user_id, current_role, current_username, user_id):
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
        description: User ID
    responses:
      200:
        description: User deleted successfully
      403:
        description: Forbidden - Admin access required
      404:
        description: User not found
    """
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    try:
        db.session.delete(user)
        db.session.commit()
        
        # SYNC: Delete replicated user from device database
        try:
            requests.delete(
                f'{DEVICE_SERVICE_URL}/users/sync/{user_id}',
                timeout=5
            )
        except Exception as sync_error:
            app.logger.warning(f'Failed to sync user deletion to device service: {sync_error}')
        
        # SYNC: Delete credentials from auth service
        try:
            requests.delete(
                f'{AUTH_SERVICE_URL}/credentials/sync/{user_id}',
                timeout=5
            )
        except Exception as sync_error:
            app.logger.warning(f'Failed to sync credential deletion to auth service: {sync_error}')
        
        return jsonify({'message': 'User deleted successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/users/username/<username>', methods=['GET'])
def get_user_by_username(username):
    """
    Get user by username (Public endpoint)
    ---
    tags:
      - Users
    parameters:
      - name: username
        in: path
        type: string
        required: true
        description: Username to lookup
    responses:
      200:
        description: User found
        schema:
          type: object
          properties:
            id:
              type: integer
            username:
              type: string
            email:
              type: string
            full_name:
              type: string
            role:
              type: string
            phone:
              type: string
            address:
              type: string
            is_active:
              type: boolean
            created_at:
              type: string
            updated_at:
              type: string
      404:
        description: User not found
    """
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'error': 'User not found'}), 404
    return jsonify(user.to_dict()), 200

if __name__ == '__main__':
    with app.app_context():
        try:
            db.create_all()
            print("Database tables created successfully")
        except Exception as e:
            print(f"Error creating tables: {e}")
    
    app.run(host='0.0.0.0', port=5002, debug=False)