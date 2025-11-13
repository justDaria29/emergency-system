from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from flasgger import Swagger
import os
import datetime
import requests
import jwt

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

print("=" * 60)
print("DEVICE SERVICE CONFIGURATION")
print("=" * 60)

database_uri = os.getenv('DATABASE_URI')
print(f"DATABASE_URI from environment: {database_uri}")

if database_uri:
    app.config['SQLALCHEMY_DATABASE_URI'] = database_uri
    print(f"Using DATABASE_URI from environment")
else:
    fallback_uri = 'mysql+pymysql://root:password@localhost:3306/device_db'
    app.config['SQLALCHEMY_DATABASE_URI'] = fallback_uri
    print(f"DATABASE_URI not set, using fallback: {fallback_uri}")

print(f"Final DATABASE_URI: {app.config['SQLALCHEMY_DATABASE_URI']}")

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'your-secret-key-change-in-production')

print("=" * 60)

db = SQLAlchemy(app)


class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username
        }

class Device(db.Model):
    __tablename__ = 'devices'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text)
    max_consumption = db.Column(db.Float, nullable=False)
    address = db.Column(db.String(255))
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)
    
    user = db.relationship('User', backref='devices')
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'max_consumption': self.max_consumption,
            'address': self.address,
            'user_id': self.user_id,
            'username': self.user.username if self.user else None,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }


def token_required(f):
    from functools import wraps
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
              example: device-service
    """
    return jsonify({'status': 'healthy', 'service': 'device-service'}), 200

@app.route('/devices', methods=['GET'])
@token_required
def get_devices(current_user_id, current_role, current_username):
    """
    Get devices list
    ---
    tags:
      - Devices
    parameters:
      - name: Authorization
        in: header
        type: string
        required: true
        description: Bearer token
        example: Bearer eyJ0eXAiOiJKV1QiLCJhbGc...
      - name: user_id
        in: query
        type: integer
        required: false
        description: Filter devices by user ID (admin only)
    responses:
      200:
        description: List of devices
        schema:
          type: array
          items:
            type: object
            properties:
              id:
                type: integer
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
              username:
                type: string
              is_active:
                type: boolean
              created_at:
                type: string
              updated_at:
                type: string
      401:
        description: Unauthorized - Invalid or missing token
    """
    user_id = request.args.get('user_id', type=int)
    
    if current_role == 'admin':
        if user_id:
            devices = Device.query.filter_by(user_id=user_id).all()
        else:
            devices = Device.query.all()
    else:
        devices = Device.query.filter_by(user_id=current_user_id).all()
    
    return jsonify([device.to_dict() for device in devices]), 200

@app.route('/devices/<int:device_id>', methods=['GET'])
@token_required
def get_device(current_user_id, current_role, current_username, device_id):
    """
    Get device by ID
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
        description: Device ID
    responses:
      200:
        description: Device details
        schema:
          type: object
          properties:
            id:
              type: integer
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
            username:
              type: string
            is_active:
              type: boolean
            created_at:
              type: string
            updated_at:
              type: string
      403:
        description: Forbidden - Clients can only access their own devices
      404:
        description: Device not found
    """
    device = Device.query.get(device_id)
    if not device:
        return jsonify({'error': 'Device not found'}), 404
    
    if current_role == 'client' and device.user_id != current_user_id:
        return jsonify({'error': 'Unauthorized access'}), 403
    
    return jsonify(device.to_dict()), 200

@app.route('/devices', methods=['POST'])
@token_required
def create_device(current_user_id, current_role, current_username):
    """
    Create a new device (Admin only)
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
              example: Smart Thermostat
            description:
              type: string
              example: Living room temperature control
            max_consumption:
              type: number
              example: 1500.0
            address:
              type: string
              example: 192.168.1.100
            user_id:
              type: integer
              example: 1
            is_active:
              type: boolean
              example: true
    responses:
      201:
        description: Device created successfully
        schema:
          type: object
          properties:
            message:
              type: string
            device:
              type: object
      400:
        description: Bad request - Missing required fields
      403:
        description: Forbidden - Admin access required
    """
    if current_role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403
    
    data = request.get_json()
    
    if not data or not data.get('name') or data.get('max_consumption') is None:
        return jsonify({'error': 'Name and max_consumption are required'}), 400
    
    try:
        max_consumption = float(data['max_consumption'])
        if max_consumption < 0:
            return jsonify({'error': 'max_consumption must be a positive number'}), 400
    except (ValueError, TypeError):
        return jsonify({'error': 'max_consumption must be a valid number'}), 400
    
   
    user_id = data.get('user_id')
    if user_id == '' or user_id == 'null':
        user_id = None
    elif user_id is not None:
        try:
            user_id = int(user_id)
        except (ValueError, TypeError):
            user_id = None
    
    device = Device(
        name=data['name'],
        description=data.get('description'),
        max_consumption=max_consumption,
        address=data.get('address'),
        user_id=user_id,
        is_active=data.get('is_active', True)
    )
    
    try:
        db.session.add(device)
        db.session.commit()
        return jsonify({'message': 'Device created successfully', 'device': device.to_dict()}), 201
    except Exception as e:
        db.session.rollback()
        app.logger.error(f'Error creating device: {e}')
        return jsonify({'error': str(e)}), 500

@app.route('/devices/<int:device_id>', methods=['PUT'])
@token_required
def update_device(current_user_id, current_role, current_username, device_id):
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
        description: Device ID
      - name: body
        in: body
        required: true
        schema:
          type: object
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
            is_active:
              type: boolean
    responses:
      200:
        description: Device updated successfully
      400:
        description: Bad request - Invalid data
      403:
        description: Forbidden - Admin access required
      404:
        description: Device or user not found
    """
    if current_role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403
    
    device = Device.query.get(device_id)
    if not device:
        return jsonify({'error': 'Device not found'}), 404
    
    data = request.get_json()
    
    if 'name' in data:
        device.name = data['name']
    if 'description' in data:
        device.description = data['description']
    if 'max_consumption' in data:
        try:
            max_consumption = float(data['max_consumption'])
            if max_consumption < 0:
                return jsonify({'error': 'max_consumption must be a positive number'}), 400
            device.max_consumption = max_consumption
        except (ValueError, TypeError):
            return jsonify({'error': 'max_consumption must be a valid number'}), 400
    if 'address' in data:
        device.address = data['address']
    if 'is_active' in data:
        device.is_active = data['is_active']
    
    if 'user_id' in data:
        user_id = data['user_id']
        if user_id == '' or user_id == 'null' or user_id is None:
            device.user_id = None
        else:
            try:
                user_id_int = int(user_id)
                user_exists = User.query.get(user_id_int)
                if not user_exists:
                    return jsonify({'error': f'User with ID {user_id_int} not found'}), 404
                device.user_id = user_id_int
            except (ValueError, TypeError):
                return jsonify({'error': 'Invalid user_id format'}), 400
    
    device.updated_at = datetime.datetime.utcnow()
    
    try:
        db.session.commit()
        return jsonify({'message': 'Device updated successfully', 'device': device.to_dict()}), 200
    except Exception as e:
        db.session.rollback()
        app.logger.error(f'Error updating device: {e}')
        return jsonify({'error': str(e)}), 500

@app.route('/devices/<int:device_id>', methods=['DELETE'])
@token_required
def delete_device(current_user_id, current_role, current_username, device_id):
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
        description: Device ID
    responses:
      200:
        description: Device deleted successfully
      403:
        description: Forbidden - Admin access required
      404:
        description: Device not found
    """
    if current_role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403
    
    device = Device.query.get(device_id)
    if not device:
        return jsonify({'error': 'Device not found'}), 404
    
    try:
        db.session.delete(device)
        db.session.commit()
        return jsonify({'message': 'Device deleted successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/devices/<int:device_id>/assign', methods=['POST'])
@token_required
def assign_device(current_user_id, current_role, current_username, device_id):
    """
    Assign device to user (Admin only)
    ---
    tags:
      - Device Assignment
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
        description: Device ID
      - name: body
        in: body
        required: true
        schema:
          type: object
          required:
            - user_id
          properties:
            user_id:
              type: integer
              example: 1
    responses:
      200:
        description: Device assigned successfully
      400:
        description: Bad request - Missing user_id
      403:
        description: Forbidden - Admin access required
      404:
        description: Device or user not found
    """
    if current_role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403
    
    device = Device.query.get(device_id)
    if not device:
        return jsonify({'error': 'Device not found'}), 404
    
    data = request.get_json()
    user_id = data.get('user_id')
    
    if user_id is None:
        return jsonify({'error': 'user_id is required'}), 400
    
    
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    device.user_id = user_id
    
    try:
        db.session.commit()
        return jsonify({'message': 'Device assigned successfully', 'device': device.to_dict()}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/devices/<int:device_id>/unassign', methods=['POST'])
@token_required
def unassign_device(current_user_id, current_role, current_username, device_id):
    """
    Unassign device from user (Admin only)
    ---
    tags:
      - Device Assignment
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
        description: Device ID
    responses:
      200:
        description: Device unassigned successfully
      403:
        description: Forbidden - Admin access required
      404:
        description: Device not found
    """
    if current_role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403
    
    device = Device.query.get(device_id)
    if not device:
        return jsonify({'error': 'Device not found'}), 404
    
    device.user_id = None
    
    try:
        db.session.commit()
        return jsonify({'message': 'Device unassigned successfully', 'device': device.to_dict()}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/users/sync', methods=['POST'])
def sync_create_user():
    """
    Create replicated user record (Internal sync endpoint)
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
          properties:
            id:
              type: integer
            username:
              type: string
    responses:
      201:
        description: User synced successfully
      400:
        description: Bad request - Missing required fields
      409:
        description: User already exists
    """
    data = request.get_json()
    
    if not data or not data.get('id') or not data.get('username'):
        return jsonify({'error': 'id and username are required'}), 400
    
    if User.query.get(data['id']):
        return jsonify({'error': 'User already exists'}), 409
    
    user = User(id=data['id'], username=data['username'])
    
    try:
        db.session.add(user)
        db.session.commit()
        return jsonify({'message': 'User synced successfully', 'user': user.to_dict()}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/users/sync/<int:user_id>', methods=['PUT'])
def sync_update_user(user_id):
    """
    Update replicated user record (Internal sync endpoint)
    ---
    tags:
      - Sync Operations
    parameters:
      - name: user_id
        in: path
        type: integer
        required: true
      - name: body
        in: body
        required: true
        schema:
          type: object
          properties:
            username:
              type: string
    responses:
      200:
        description: User synced successfully
      404:
        description: User not found
    """
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    data = request.get_json()
    
    if 'username' in data:
        user.username = data['username']
    
    try:
        db.session.commit()
        return jsonify({'message': 'User synced successfully', 'user': user.to_dict()}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/users/sync/<int:user_id>', methods=['DELETE'])
def sync_delete_user(user_id):
    """
    Delete replicated user record (Internal sync endpoint)
    ---
    tags:
      - Sync Operations
    parameters:
      - name: user_id
        in: path
        type: integer
        required: true
    responses:
      200:
        description: User synced (deleted) successfully
      404:
        description: User not found
    """
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    try:
        Device.query.filter_by(user_id=user_id).update({'user_id': None})
        db.session.delete(user)
        db.session.commit()
        return jsonify({'message': 'User synced (deleted) successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    with app.app_context():
        try:
            db.create_all()
            print("Database tables created successfully")
        except Exception as e:
            print(f"Error creating tables: {e}")
    
    app.run(host='0.0.0.0', port=5003, debug=False)