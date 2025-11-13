from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from flasgger import Swagger
import jwt
import datetime
import os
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
    app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:password@localhost:3307/credentials_db'

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'your-secret-key-change-in-production')

db = SQLAlchemy(app)


class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='client')
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'role': self.role,
            'created_at': self.created_at.isoformat()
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
            current_user = User.query.get(data['user_id'])
            if not current_user:
                return jsonify({'error': 'Invalid token'}), 401
        except jwt.ExpiredSignatureError:
            return jsonify({'error': 'Token has expired'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'error': 'Invalid token'}), 401
        
        return f(current_user, *args, **kwargs)
    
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
              example: auth-service
    """
    return jsonify({'status': 'healthy', 'service': 'auth-service'}), 200


@app.route('/login', methods=['POST'])
def login():
    """
    User login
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
              description: JWT authentication token
            user:
              type: object
              properties:
                id:
                  type: integer
                username:
                  type: string
                role:
                  type: string
      400:
        description: Missing username or password
      401:
        description: Invalid credentials
    """
    data = request.get_json() 
    
    if not data or not data.get('username') or not data.get('password'):
        return jsonify({'error': 'Username and password are required'}), 400
    
    user = User.query.filter_by(username=data['username']).first()
    
    if not user or not user.check_password(data['password']):
        return jsonify({'error': 'Invalid credentials'}), 401

    token = jwt.encode({
        'user_id': user.id,
        'username': user.username,
        'role': user.role,
        'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=24)
    }, app.config['SECRET_KEY'], algorithm='HS256') 
    

    return jsonify({
        'token': token,
        'user': user.to_dict()
    }), 200


@app.route('/verify', methods=['GET', 'POST'])
@token_required
def verify_token(current_user):
    """
    Verify JWT token validity
    ---
    tags:
      - Authentication
    parameters:
      - name: Authorization
        in: header
        type: string
        required: true
        description: Bearer token
        example: Bearer eyJ0eXAiOiJKV1QiLCJhbGc...
    responses:
      200:
        description: Token is valid
        schema:
          type: object
          properties:
            valid:
              type: boolean
              example: true
            user:
              type: object
              properties:
                id:
                  type: integer
                username:
                  type: string
                role:
                  type: string
      401:
        description: Token is invalid or expired
    """
    return jsonify({
        'valid': True,
        'user': current_user.to_dict()
    }), 200

@app.route('/users/<int:user_id>', methods=['DELETE']) 
@token_required
def delete_user_credentials(current_user, user_id): 
    """
    Delete user credentials (Admin only)
    ---
    tags:
      - Credentials Management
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
        description: User ID to delete
    responses:
      200:
        description: User credentials deleted successfully
      403:
        description: Admin access required
      404:
        description: User not found
      500:
        description: Server error
    """
    if current_user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403
    
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    try:
        db.session.delete(user)
        db.session.commit()
        return jsonify({'message': 'User credentials deleted successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500 

@app.route('/credentials/sync', methods=['POST'])
def sync_create_credentials():
    """
    Create credentials with specific ID (Internal sync endpoint)
    ---
    tags:
      - Sync Operations
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          required:
            - id
            - username
            - password
          properties:
            id:
              type: integer
              description: User ID from user service
            username:
              type: string
            password:
              type: string
            role:
              type: string
              default: client
    responses:
      201:
        description: Credentials created successfully
      409:
        description: Credentials already exist
      400:
        description: Missing required fields
      500:
        description: Server error
    """
    data = request.get_json()
    
    if not data or not data.get('id') or not data.get('username') or not data.get('password'):
        return jsonify({'error': 'id, username and password are required'}), 400
    
    if User.query.get(data['id']):
        return jsonify({'error': 'Credentials already exist for this ID'}), 409
    
    if User.query.filter_by(username=data['username']).first():
        return jsonify({'error': 'Username already exists'}), 409
    
    user = User(
        id=data['id'],
        username=data['username'],
        role=data.get('role', 'client')
    )
    user.set_password(data['password'])
    
    try:
        db.session.add(user)
        db.session.commit()
        return jsonify({'message': 'Credentials created successfully'}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/credentials/sync/<int:user_id>', methods=['DELETE'])
def sync_delete_credentials(user_id):
    """
    Delete credentials (Internal sync endpoint)
    ---
    tags:
      - Sync Operations
    parameters:
      - name: user_id
        in: path
        type: integer
        required: true
        description: User ID to delete
    responses:
      200:
        description: Credentials deleted successfully
      500:
        description: Server error
    """
    user = User.query.get(user_id)
    if not user:
        return jsonify({'message': 'User not found (already deleted)'}), 200
    
    try:
        db.session.delete(user)
        db.session.commit()
        return jsonify({'message': 'Credentials deleted successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        
        admin_exists = User.query.filter_by(username='admin').first()
        if not admin_exists:
            admin = User(username='admin', role='admin')
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
            print("Default admin user created (username: admin, password: admin123)")
        else:
            print("Admin user already exists")
    
    app.run(host='0.0.0.0', port=5001, debug=True)