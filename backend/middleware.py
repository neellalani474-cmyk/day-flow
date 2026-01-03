from fastapi import HTTPException, Depends, Header, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from datetime import datetime, timezone
import os
from models import UserRole

security = HTTPBearer()

JWT_SECRET = os.environ.get('JWT_SECRET', 'your-super-secret-jwt-key')
JWT_ALGORITHM = 'HS256'

def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        token = credentials.credentials
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = payload.get('user_id')
        role = payload.get('role')
        employee_id = payload.get('employee_id')
        
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        
        return {
            'user_id': user_id,
            'role': role,
            'employee_id': employee_id
        }
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

def require_role(allowed_roles: list):
    def role_checker(current_user: dict = Depends(verify_token)):
        if current_user['role'] not in allowed_roles:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return current_user
    return role_checker

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    return verify_token(credentials)

def is_admin_or_hr(current_user: dict = Depends(verify_token)):
    if current_user['role'] not in [UserRole.ADMIN, UserRole.HR]:
        raise HTTPException(status_code=403, detail="Admin or HR access required")
    return current_user

def is_admin(current_user: dict = Depends(verify_token)):
    if current_user['role'] != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user
