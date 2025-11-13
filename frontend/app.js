const API_BASE = '/api';  
const AUTH_API = `${API_BASE}/auth`;
const USER_API = `${API_BASE}/users`;
const DEVICE_API = `${API_BASE}/devices`;


console.log('API Configuration (Traefik Routing):');
console.log('API_BASE:', API_BASE);
console.log('AUTH_API:', AUTH_API);
console.log('USER_API:', USER_API);
console.log('DEVICE_API:', DEVICE_API);
console.log('All requests go through Traefik on port 80');


let currentUser = null;
let authToken = null;
let users = [];
let devices = [];


document.addEventListener('DOMContentLoaded', () => {
    checkAuth();
    setupEventListeners();
});


function checkAuth() {
    authToken = sessionStorage.getItem('authToken');
    const userStr = sessionStorage.getItem('currentUser');
    
    if (authToken && userStr) {
        currentUser = JSON.parse(userStr);
        if (currentUser.role === 'admin') {
            showAdminDashboard();
        } else {
            showClientDashboard();
        }
    } else {
        showPage('loginPage');
    }
}


function setupEventListeners() {
    
    document.getElementById('loginForm').addEventListener('submit', handleLogin);
    
    
    document.getElementById('logoutBtn').addEventListener('click', handleLogout);
    document.getElementById('clientLogoutBtn').addEventListener('click', handleLogout);
    
    
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const tabName = btn.dataset.tab;
            switchTab(tabName);
        });
    });
    
   
    document.getElementById('addUserBtn').addEventListener('click', () => openUserModal());
    document.getElementById('addDeviceBtn').addEventListener('click', () => openDeviceModal());
    
    
    document.querySelectorAll('.close').forEach(btn => {
        btn.addEventListener('click', () => {
            btn.closest('.modal').classList.remove('show');
        });
    });
    
    document.getElementById('cancelUserBtn').addEventListener('click', () => {
        document.getElementById('userModal').classList.remove('show');
    });
    
    document.getElementById('cancelDeviceBtn').addEventListener('click', () => {
        document.getElementById('deviceModal').classList.remove('show');
    });
    
    
    document.getElementById('userForm').addEventListener('submit', handleUserSubmit);
    document.getElementById('deviceForm').addEventListener('submit', handleDeviceSubmit);
}


function showPage(pageId) {
    document.querySelectorAll('.page').forEach(page => {
        page.classList.remove('active');
    });
    document.getElementById(pageId).classList.add('active');
}


function switchTab(tabName) {
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.classList.remove('active');
    });
    document.querySelectorAll('.tab-content').forEach(content => {
        content.classList.remove('active');
    });
    
    document.querySelector(`[data-tab="${tabName}"]`).classList.add('active');
    document.getElementById(`${tabName}Tab`).classList.add('active');
}


async function handleLogin(e) {
    e.preventDefault();
    
    const username = document.getElementById('loginUsername').value;
    const password = document.getElementById('loginPassword').value;
    const errorEl = document.getElementById('loginError');
    
    console.log('Attempting login to:', `${AUTH_API}/login`);
    
    try {
        const response = await fetch(`${AUTH_API}/login`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, password })
        });
        
        console.log('Login response status:', response.status);
        
        
        const contentType = response.headers.get('content-type');
        if (!contentType || !contentType.includes('application/json')) {
            const text = await response.text();
            console.error('Non-JSON response received:', text.substring(0, 200));
            showError(errorEl, 'Server error: Invalid response format. Check if services are running.');
            return;
        }
        
        const data = await response.json();
        
        if (response.ok) {
            authToken = data.token;
            currentUser = data.user;
            sessionStorage.setItem('authToken', authToken);
            sessionStorage.setItem('currentUser', JSON.stringify(currentUser));
            
            if (currentUser.role === 'admin') {
                showAdminDashboard();
            } else {
                showClientDashboard();
            }
        } else {
            showError(errorEl, data.error || 'Login failed');
        }
    } catch (error) {
        console.error('Login error:', error);
        showError(errorEl, `Network error: ${error.message}. Ensure all services are running.`);
    }
}


function handleLogout() {
    sessionStorage.removeItem('authToken');
    sessionStorage.removeItem('currentUser');
    authToken = null;
    currentUser = null;
    showPage('loginPage');
}


async function showAdminDashboard() {
    showPage('adminPage');
    document.getElementById('adminUsername').textContent = `Welcome, ${currentUser.username}`;
    await loadUsers();
    await loadDevices();
}


async function showClientDashboard() {
    showPage('clientPage');
    document.getElementById('clientUsername').textContent = `Welcome, ${currentUser.username}`;
    await loadClientDevices();
}


async function loadUsers() {
    try {
        console.log('Loading users from:', `${USER_API}/users`);
        const response = await fetch(`${USER_API}/users`, {
            headers: { 'Authorization': `Bearer ${authToken}` }
        });
        
        console.log('Users response status:', response.status);
        
        const contentType = response.headers.get('content-type');
        if (!contentType || !contentType.includes('application/json')) {
            const text = await response.text();
            console.error('Non-JSON response received:', text.substring(0, 200));
            return;
        }
        
        if (response.ok) {
            users = await response.json();
            renderUsersTable();
        } else {
            const data = await response.json();
            console.error('Failed to load users:', data);
        }
    } catch (error) {
        console.error('Error loading users:', error);
    }
}


function renderUsersTable() {
    const tbody = document.getElementById('usersTableBody');
    tbody.innerHTML = '';
    
    users.forEach(user => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
            <td>${user.id}</td>
            <td>${user.username}</td>
            <td>${user.full_name || '-'}</td>
            <td>${user.email || '-'}</td>
            <td><span class="status-badge ${user.role === 'admin' ? 'status-active' : ''}">${user.role}</span></td>
            <td>${user.phone || '-'}</td>
            <td class="action-btns">
                <button class="btn btn-success" onclick="editUser(${user.id})">Edit</button>
                <button class="btn btn-danger" onclick="deleteUser(${user.id})">Delete</button>
            </td>
        `;
        tbody.appendChild(tr);
    });
}


async function loadDevices() {
    try {
        console.log('Loading devices from:', `${DEVICE_API}/devices`);
        const response = await fetch(`${DEVICE_API}/devices`, {
            headers: { 'Authorization': `Bearer ${authToken}` }
        });
        
        console.log('Devices response status:', response.status);
        
        const contentType = response.headers.get('content-type');
        if (!contentType || !contentType.includes('application/json')) {
            const text = await response.text();
            console.error('Non-JSON response received:', text.substring(0, 200));
            return;
        }
        
        if (response.ok) {
            devices = await response.json();
            renderDevicesTable();
            populateUserDropdown();
        } else {
            const data = await response.json();
            console.error('Failed to load devices:', data);
        }
    } catch (error) {
        console.error('Error loading devices:', error);
    }
}


function renderDevicesTable() {
    const tbody = document.getElementById('devicesTableBody');
    tbody.innerHTML = '';
    
    devices.forEach(device => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
            <td>${device.id}</td>
            <td>${device.name}</td>
            <td>${device.description || '-'}</td>
            <td>${device.max_consumption}</td>
            <td>${device.address || '-'}</td>
            <td>${device.username || 'Unassigned'}</td>
            <td><span class="status-badge ${device.is_active ? 'status-active' : 'status-inactive'}">${device.is_active ? 'Active' : 'Inactive'}</span></td>
            <td class="action-btns">
                <button class="btn btn-success" onclick="editDevice(${device.id})">Edit</button>
                <button class="btn btn-danger" onclick="deleteDevice(${device.id})">Delete</button>
            </td>
        `;
        tbody.appendChild(tr);
    });
}


async function loadClientDevices() {
    try {
        console.log('Loading client devices from:', `${DEVICE_API}/devices`);
        const response = await fetch(`${DEVICE_API}/devices`, {
            headers: { 'Authorization': `Bearer ${authToken}` }
        });
        
        const contentType = response.headers.get('content-type');
        if (!contentType || !contentType.includes('application/json')) {
            const text = await response.text();
            console.error('Non-JSON response received:', text.substring(0, 200));
            return;
        }
        
        if (response.ok) {
            const clientDevices = await response.json();
            renderClientDevicesTable(clientDevices);
        } else {
            const data = await response.json();
            console.error('Failed to load devices:', data);
        }
    } catch (error) {
        console.error('Error loading devices:', error);
    }
}


function renderClientDevicesTable(clientDevices) {
    const tbody = document.getElementById('clientDevicesTableBody');
    const noDataMsg = document.getElementById('noDevicesMessage');
    tbody.innerHTML = '';
    
    if (clientDevices.length === 0) {
        noDataMsg.style.display = 'block';
        document.getElementById('clientDevicesTable').style.display = 'none';
    } else {
        noDataMsg.style.display = 'none';
        document.getElementById('clientDevicesTable').style.display = 'table';
        
        clientDevices.forEach(device => {
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td>${device.id}</td>
                <td>${device.name}</td>
                <td>${device.description || '-'}</td>
                <td>${device.max_consumption}</td>
                <td>${device.address || '-'}</td>
                <td><span class="status-badge ${device.is_active ? 'status-active' : 'status-inactive'}">${device.is_active ? 'Active' : 'Inactive'}</span></td>
            `;
            tbody.appendChild(tr);
        });
    }
}


function populateUserDropdown() {
    const select = document.getElementById('deviceUser');
    select.innerHTML = '<option value="">-- Not Assigned --</option>';
    
    users.forEach(user => {
        const option = document.createElement('option');
        option.value = user.id;
        option.textContent = `${user.username} (${user.role})`;
        select.appendChild(option);
    });
}


function openUserModal(userId = null) {
    const modal = document.getElementById('userModal');
    const form = document.getElementById('userForm');
    const title = document.getElementById('userModalTitle');
    const passwordField = document.getElementById('passwordField');
    const passwordInput = document.getElementById('userPassword');
    
    form.reset();
    document.getElementById('userModalError').classList.remove('show');
    
    if (userId) {
        const user = users.find(u => u.id === userId);
        if (user) {
            title.textContent = 'Edit User';
            document.getElementById('userId').value = user.id;
            document.getElementById('userUsername').value = user.username;
            document.getElementById('userFullName').value = user.full_name || '';
            document.getElementById('userEmail').value = user.email || '';
            document.getElementById('userRole').value = user.role;
            document.getElementById('userPhone').value = user.phone || '';
            document.getElementById('userAddress').value = user.address || '';
            
            passwordField.style.display = 'none';
            passwordInput.removeAttribute('required');
        }
    } else {
        title.textContent = 'Add User';
        document.getElementById('userId').value = '';
        
        passwordField.style.display = 'block';
        passwordInput.setAttribute('required', 'required');
    }
    
    modal.classList.add('show');
}


async function handleUserSubmit(e) {
    e.preventDefault();
    
    const userId = document.getElementById('userId').value;
    const userData = {
        username: document.getElementById('userUsername').value,
        full_name: document.getElementById('userFullName').value,
        email: document.getElementById('userEmail').value,
        role: document.getElementById('userRole').value,
        phone: document.getElementById('userPhone').value,
        address: document.getElementById('userAddress').value
    };
    
    if (!userId) {
        const password = document.getElementById('userPassword').value;
        if (!password) {
            showError(document.getElementById('userModalError'), 'Password is required for new users');
            return;
        }
        userData.password = password;
    }
    
    const errorEl = document.getElementById('userModalError');
    
    try {
        const url = userId ? `${USER_API}/users/${userId}` : `${USER_API}/users`;
        const method = userId ? 'PUT' : 'POST';
        
        const response = await fetch(url, {
            method,
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${authToken}`
            },
            body: JSON.stringify(userData)
        });
        
        const data = await response.json();
        
        if (response.ok) {
            document.getElementById('userModal').classList.remove('show');
            await loadUsers();
            await loadDevices();
        } else {
            showError(errorEl, data.error || 'Operation failed');
        }
    } catch (error) {
        showError(errorEl, 'Network error. Please try again.');
    }
}

function editUser(userId) {
    openUserModal(userId);
}


async function deleteUser(userId) {
    if (!confirm('Are you sure you want to delete this user?')) return;
    
    try {
        const response = await fetch(`${USER_API}/users/${userId}`, {
            method: 'DELETE',
            headers: { 'Authorization': `Bearer ${authToken}` }
        });
        
        if (response.ok) {
            await loadUsers();
            await loadDevices();
        } else {
            const data = await response.json();
            alert(data.error || 'Failed to delete user');
        }
    } catch (error) {
        console.error('Error deleting user:', error);
        alert('Network error. Please try again.');
    }
}


function openDeviceModal(deviceId = null) {
    const modal = document.getElementById('deviceModal');
    const form = document.getElementById('deviceForm');
    const title = document.getElementById('deviceModalTitle');
    
    form.reset();
    document.getElementById('deviceModalError').classList.remove('show');
    
    if (deviceId) {
        const device = devices.find(d => d.id === deviceId);
        if (device) {
            title.textContent = 'Edit Device';
            document.getElementById('deviceId').value = device.id;
            document.getElementById('deviceName').value = device.name;
            document.getElementById('deviceDescription').value = device.description || '';
            document.getElementById('deviceMaxConsumption').value = device.max_consumption;
            document.getElementById('deviceAddress').value = device.address || '';
            document.getElementById('deviceUser').value = device.user_id || '';
            document.getElementById('deviceActive').checked = device.is_active;
        }
    } else {
        title.textContent = 'Add Device';
        document.getElementById('deviceId').value = '';
        document.getElementById('deviceActive').checked = true;
    }
    
    modal.classList.add('show');
}


async function handleDeviceSubmit(e) {
    e.preventDefault();
    
    const deviceId = document.getElementById('deviceId').value;
    const userIdValue = document.getElementById('deviceUser').value;
    
    const deviceData = {
        name: document.getElementById('deviceName').value,
        description: document.getElementById('deviceDescription').value,
        max_consumption: parseFloat(document.getElementById('deviceMaxConsumption').value),
        address: document.getElementById('deviceAddress').value,
        user_id: userIdValue === '' ? null : parseInt(userIdValue),
        is_active: document.getElementById('deviceActive').checked
    };
    
    const errorEl = document.getElementById('deviceModalError');
    
    try {
        const url = deviceId ? `${DEVICE_API}/devices/${deviceId}` : `${DEVICE_API}/devices`;
        const method = deviceId ? 'PUT' : 'POST';
        
        const response = await fetch(url, {
            method,
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${authToken}`
            },
            body: JSON.stringify(deviceData)
        });
        
        const data = await response.json();
        
        if (response.ok) {
            document.getElementById('deviceModal').classList.remove('show');
            await loadDevices();
        } else {
            showError(errorEl, data.error || 'Operation failed');
        }
    } catch (error) {
        showError(errorEl, 'Network error. Please try again.');
    }
}


function editDevice(deviceId) {
    openDeviceModal(deviceId);
}

async function deleteDevice(deviceId) {
    if (!confirm('Are you sure you want to delete this device?')) return;
    
    try {
        const response = await fetch(`${DEVICE_API}/devices/${deviceId}`, {
            method: 'DELETE',
            headers: { 'Authorization': `Bearer ${authToken}` }
        });
        
        if (response.ok) {
            await loadDevices();
        } else {
            const data = await response.json();
            alert(data.error || 'Failed to delete device');
        }
    } catch (error) {
        console.error('Error deleting device:', error);
        alert('Network error. Please try again.');
    }
}


function showError(element, message) {
    element.textContent = message;
    element.classList.add('show');
    setTimeout(() => {
        element.classList.remove('show');
    }, 5000);
}

function showSuccess(element, message) {
    element.textContent = message;
    element.classList.add('show');
    setTimeout(() => {
        element.classList.remove('show');
    }, 5000);
}