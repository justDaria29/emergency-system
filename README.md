# Energy Management System

A microservices-based energy management platform with load balancing, featuring user authentication, device management, and real-time monitoring capabilities.

## 🏗️ Architecture Overview

The system consists of:
- **Frontend**: HTML/CSS/JavaScript interface
- **Traefik**: Reverse proxy and load balancer
- **API Gateway**: Routes and authenticates requests (3 replicas)
- **Authentication Service**: JWT-based authentication (2 replicas)
- **User Management Service**: User CRUD operations (2 replicas)
- **Device Management Service**: Device monitoring and control (2 replicas)
- **MySQL Databases**: Three separate databases for data isolation


## 🔧 Build Instructions

### 1. Clone the Repository

```bash
git clone <repository-url>
cd energy-management-system
```

### 2. Project Structure

Ensure your project has the following structure:

```
energy-management-system/
├── docker-compose.yml
├── gateway/
│   ├── app.py
│   ├── Dockerfile
│   └── requirements.txt
├── auth-service/
│   ├── app.py
│   ├── Dockerfile
│   └── requirements.txt
├── user-service/
│   ├── app.py
│   ├── Dockerfile
│   └── requirements.txt
├── device-service/
│   ├── app.py
│   ├── Dockerfile
│   └── requirements.txt
└── frontend/
    ├── index.html
    ├── app.js
    ├── styles.css
    └── Dockerfile
```

### 3. Build Docker Images

Build all service images:

```bash
docker-compose build
```

### 4. Configuration

#### Port Mappings

| Service           | Internal Port | External Port | Description              |
|-------------------|---------------|---------------|--------------------------|
| Frontend          | 80            | 80            | Web interface            |
| Traefik Dashboard | 8080          | 8080          | Load balancer monitoring |
| API Gateway       | 5000          | -             | Internal only            |
| Auth Service      | 5001          | -             | Internal only            |
| User Service      | 5002          | -             | Internal only            |
| Device Service    | 5003          | -             | Internal only            |
| Credentials DB    | 3306          | 3307          | MySQL database           |
| Users DB          | 3306          | 3308          | MySQL database           |
| Devices DB        | 3306          | 3309          | MySQL database           |

## 🚀 Execution Instructions

####  Load Balanced Deployment 

The `docker-compose.yml` is pre-configured with load balancing:
- 3x API Gateway replicas
- 2x Authentication Service replicas
- 2x User Management Service replicas
- 2x Device Management Service replicas
- 2x Frontend replicas

```bash
# Start with load balancing (uses deploy.replicas from docker-compose.yml)
docker-compose up -d

# Verify replicas are running
docker-compose ps
```

### Verifying Deployment

1. **Check all containers are running**:
```bash
docker-compose ps
```

All services should show status as "Up" or "healthy"

2. **Check service health**:
```bash
# API Gateway
curl http://localhost/api/health

# Traefik Dashboard
open http://localhost:8080
```

3. **View logs**:
```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f api-gateway
docker-compose logs -f auth-service
```

### Accessing the Application

- **Frontend**: http://localhost
- **Traefik Dashboard**: http://localhost:8080
- **API Documentation**: http://localhost/api/swagger

### Default Credentials

The system creates a default admin user:
- **Username**: `admin`
- **Password**: `admin123`

## 📊 Monitoring

### Traefik Dashboard

Access real-time load balancing metrics:
```
http://localhost:8080
```

Shows:
- Active services and replicas
- Request routing
- Health check status
- Load distribution
