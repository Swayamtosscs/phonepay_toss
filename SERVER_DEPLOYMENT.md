# Server Deployment Guide

## Server Information
- **Server IP**: 103.14.120.163
- **Frontend Port**: 6001
- **Backend Port**: 6000

## Prerequisites
1. Node.js and npm installed on the server
2. MongoDB running on the server
3. PM2 installed globally (`npm install -g pm2`)

## Environment Configuration (.env files)

### Backend .env File

Create a `.env` file in `phone_pe_backend/` directory:

```env
# Backend Port Configuration
PORT=6000

# Server Host (IP address or hostname)
SERVER_HOST=103.14.120.163

# Frontend Port (for CORS and email links)
FRONTEND_PORT=6001

# Frontend URL (for email links and redirects)
VENDOR_PORTAL_URL=http://103.14.120.163:6001
FRONTEND_URL=http://103.14.120.163:6001

# CORS Origins (comma-separated list)
CORS_ORIGINS=http://localhost:6001,http://103.14.120.163:6001

# MongoDB Configuration
MONGO_URI=mongodb://127.0.0.1:27017/vendor_portal
# Or for production:
# MONGODB_URI=mongodb://your-production-mongo-uri

# Email Configuration
EMAIL_USER=your-email@gmail.com
EMAIL_PASS=your-app-password

# JWT Secrets (will be auto-generated if not provided)
# JWT_ACCESS_SECRET=
# JWT_REFRESH_SECRET=
# SESSION_SECRET=

# Node Environment
NODE_ENV=production
```

### Frontend .env File

Create a `.env` file in `Vendor_portal_fronted/` directory:

```env
# Frontend Port Configuration
VITE_PORT=6001

# Backend API Configuration
VITE_BACKEND_HOST=103.14.120.163
VITE_BACKEND_PORT=6000

# Server IP (for production deployment)
VITE_SERVER_IP=103.14.120.163
SERVER_IP=103.14.120.163

# API Target (for Vite proxy in development - leave empty for default)
VITE_API_TARGET=
```

### Local Development .env Files

For local development, use these values:

**Backend `.env`:**
```env
PORT=6000
SERVER_HOST=localhost
FRONTEND_PORT=6001
VENDOR_PORTAL_URL=http://localhost:6001
FRONTEND_URL=http://localhost:6001
CORS_ORIGINS=http://localhost:6001
NODE_ENV=development
```

**Frontend `.env`:**
```env
VITE_PORT=6001
VITE_BACKEND_HOST=localhost
VITE_BACKEND_PORT=6000
VITE_SERVER_IP=localhost
SERVER_IP=localhost
```

## Backend Deployment Steps

1. **Navigate to backend directory:**
   ```bash
   cd phone_pe_backend
   ```

2. **Create `.env` file** with the configuration above

3. **Install dependencies (if not already installed):**
   ```bash
   npm install
   ```

4. **Build the TypeScript code:**
   ```bash
   npm run build
   ```

5. **Start backend with PM2:**
   ```bash
   pm2 start ecosystem.config.js --env production
   ```

   Or manually:
   ```bash
   pm2 start dist/server.js --name vendor-portal-backend
   ```

6. **Save PM2 configuration:**
   ```bash
   pm2 save
   pm2 startup
   ```

## Frontend Deployment Steps

1. **Navigate to frontend directory:**
   ```bash
   cd Vendor_portal_fronted
   ```

2. **Create `.env` file** with the configuration above

3. **Install dependencies (if not already installed):**
   ```bash
   npm install
   ```

4. **Build the React application:**
   ```bash
   npm run build
   ```

5. **Start frontend server:**
   ```bash
   npm run serve
   ```

   Or with PM2:
   ```bash
   pm2 start server.js --name vendor-portal-frontend
   ```

6. **Save PM2 configuration:**
   ```bash
   pm2 save
   ```

## Access the Application

- **Frontend**: http://103.14.120.163:6001
- **Backend API**: http://103.14.120.163:6000/api
- **Health Check**: http://103.14.120.163:6000/health

## Local Development

- **Frontend**: http://localhost:6001 (development mode: `npm run dev`)
- **Backend**: http://localhost:6000 (development mode: `npm run dev`)

Both local and server use the same ports (6001 for frontend, 6000 for backend). Configuration is managed via `.env` files.

## PM2 Management Commands

```bash
# View running processes
pm2 list

# View logs
pm2 logs vendor-portal-backend
pm2 logs vendor-portal-frontend

# Restart services
pm2 restart vendor-portal-backend
pm2 restart vendor-portal-frontend

# Stop services
pm2 stop vendor-portal-backend
pm2 stop vendor-portal-frontend

# Delete services
pm2 delete vendor-portal-backend
pm2 delete vendor-portal-frontend
```

## Firewall Configuration

Make sure ports 6000 and 6001 are open in your server firewall:

```bash
# For Ubuntu/Debian
sudo ufw allow 6000/tcp
sudo ufw allow 6001/tcp

# For CentOS/RHEL
sudo firewall-cmd --permanent --add-port=6000/tcp
sudo firewall-cmd --permanent --add-port=6001/tcp
sudo firewall-cmd --reload
```

## Notes

- All configuration is managed via `.env` files
- Ports are consistent: 6001 (frontend) and 6000 (backend) for both local and server
- Old ports (5009, 5010) and IP (122.175.214.200) have been completely removed
- No code flow changes - only configuration changes

