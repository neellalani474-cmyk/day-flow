from fastapi import FastAPI, APIRouter, HTTPException, Depends, UploadFile, File, Request
from fastapi.responses import FileResponse, StreamingResponse
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
from pathlib import Path
import os
import logging
from datetime import datetime, timezone, timedelta
import socketio
import io

from models import (
    User, UserCreate, UserLogin, UserRole,
    EmployeeProfile, ProfileCreate, ProfileUpdate, AdminProfileUpdate,
    Attendance, CheckInOut, AttendanceStatus,
    LeaveRequest, LeaveRequestCreate, LeaveAction, LeaveStatus, LeaveHistory, LeaveType,
    Payroll, PayrollCreate,
    Notification, AuditLog,
    SalaryStructure, JobDetails, EmergencyContact, Document
)
from middleware import verify_token, is_admin_or_hr, is_admin, get_current_user
from utils import (
    hash_password, verify_password, create_access_token, create_refresh_token,
    generate_verification_token, send_verification_email, send_password_reset_email,
    send_leave_notification
)

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

UPLOAD_DIR = ROOT_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

sio = socketio.AsyncServer(async_mode='asgi', cors_allowed_origins='*')
app = FastAPI()
socket_app = socketio.ASGIApp(sio, app)

api_router = APIRouter(prefix="/api")

@sio.event
async def connect(sid, environ):
    logger.info(f"Client connected: {sid}")

@sio.event
async def disconnect(sid):
    logger.info(f"Client disconnected: {sid}")

async def emit_notification(user_id: str, notification: dict):
    await sio.emit('notification', notification, room=user_id)

@api_router.get("/")
async def root():
    return {"message": "Dayflow HRMS API", "version": "1.0.0"}

@api_router.post("/auth/signup")
async def signup(user_data: UserCreate):
    existing = await db.users.find_one({"email": user_data.email}, {"_id": 0})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    existing_emp = await db.users.find_one({"employee_id": user_data.employee_id}, {"_id": 0})
    if existing_emp:
        raise HTTPException(status_code=400, detail="Employee ID already exists")
    
    verification_token = generate_verification_token()
    
    user = User(
        employee_id=user_data.employee_id,
        email=user_data.email,
        password_hash=hash_password(user_data.password),
        role=user_data.role or UserRole.EMPLOYEE,
        verification_token=verification_token
    )
    
    user_dict = user.model_dump()
    await db.users.insert_one(user_dict)
    
    await send_verification_email(user.email, verification_token)
    
    return {
        "success": True,
        "message": "User registered successfully. Please check your email to verify your account.",
        "user_id": user.user_id,
        "email": user.email
    }

@api_router.get("/auth/verify-email")
async def verify_email(token: str):
    user = await db.users.find_one({"verification_token": token}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=400, detail="Invalid verification token")
    
    await db.users.update_one(
        {"verification_token": token},
        {"$set": {"is_verified": True, "verification_token": None, "updated_at": datetime.now(timezone.utc).isoformat()}}
    )
    
    return {"success": True, "message": "Email verified successfully"}

@api_router.post("/auth/signin")
async def signin(credentials: UserLogin):
    user = await db.users.find_one({"email": credentials.email}, {"_id": 0})
    if not user or not verify_password(credentials.password, user['password_hash']):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    if not user['is_verified']:
        raise HTTPException(status_code=403, detail="Please verify your email before signing in")
    
    access_token = create_access_token({
        "user_id": user['user_id'],
        "email": user['email'],
        "role": user['role'],
        "employee_id": user['employee_id']
    })
    
    refresh_token = create_refresh_token({
        "user_id": user['user_id']
    })
    
    refresh_token_hash = hash_password(refresh_token)
    
    await db.users.update_one(
        {"user_id": user['user_id']},
        {"$set": {
            "last_login": datetime.now(timezone.utc).isoformat(),
            "refresh_token_hash": refresh_token_hash,
            "updated_at": datetime.now(timezone.utc).isoformat()
        }}
    )
    
    return {
        "success": True,
        "access_token": access_token,
        "refresh_token": refresh_token,
        "user": {
            "user_id": user['user_id'],
            "employee_id": user['employee_id'],
            "email": user['email'],
            "role": user['role']
        }
    }

@api_router.post("/auth/forgot-password")
async def forgot_password(email: str):
    user = await db.users.find_one({"email": email}, {"_id": 0})
    if not user:
        return {"success": True, "message": "If email exists, reset link has been sent"}
    
    reset_token = generate_verification_token()
    reset_token_expires = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    
    await db.users.update_one(
        {"email": email},
        {"$set": {
            "reset_token": reset_token,
            "reset_token_expires": reset_token_expires,
            "updated_at": datetime.now(timezone.utc).isoformat()
        }}
    )
    
    await send_password_reset_email(email, reset_token)
    
    return {"success": True, "message": "Password reset link sent to your email"}

@api_router.post("/auth/reset-password")
async def reset_password(token: str, new_password: str):
    user = await db.users.find_one({"reset_token": token}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=400, detail="Invalid reset token")
    
    if datetime.fromisoformat(user['reset_token_expires']) < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Reset token has expired")
    
    await db.users.update_one(
        {"reset_token": token},
        {"$set": {
            "password_hash": hash_password(new_password),
            "reset_token": None,
            "reset_token_expires": None,
            "updated_at": datetime.now(timezone.utc).isoformat()
        }}
    )
    
    return {"success": True, "message": "Password reset successfully"}

@api_router.get("/auth/me")
async def get_me(current_user: dict = Depends(verify_token)):
    user = await db.users.find_one({"user_id": current_user['user_id']}, {"_id": 0, "password_hash": 0, "refresh_token_hash": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    profile = await db.profiles.find_one({"user_id": current_user['user_id']}, {"_id": 0})
    
    return {
        "success": True,
        "user": user,
        "profile": profile
    }

@api_router.post("/profiles")
async def create_profile(profile_data: ProfileCreate, current_user: dict = Depends(verify_token)):
    existing = await db.profiles.find_one({"user_id": current_user['user_id']}, {"_id": 0})
    if existing:
        raise HTTPException(status_code=400, detail="Profile already exists")
    
    profile = EmployeeProfile(
        user_id=current_user['user_id'],
        employee_id=current_user['employee_id'],
        first_name=profile_data.first_name,
        last_name=profile_data.last_name,
        phone=profile_data.phone,
        address=profile_data.address,
        job_details=JobDetails(
            title=profile_data.job_title,
            department=profile_data.department,
            joining_date=profile_data.joining_date,
            employment_type="full-time"
        ),
        salary_structure=SalaryStructure(basic=profile_data.basic_salary),
        emergency_contact=EmergencyContact(
            name=profile_data.emergency_contact_name,
            relationship=profile_data.emergency_contact_relationship,
            phone=profile_data.emergency_contact_phone
        )
    )
    
    profile_dict = profile.model_dump()
    await db.profiles.insert_one(profile_dict)
    
    return {"success": True, "message": "Profile created successfully", "profile": profile}

@api_router.get("/profiles/me")
async def get_my_profile(current_user: dict = Depends(verify_token)):
    profile = await db.profiles.find_one({"user_id": current_user['user_id']}, {"_id": 0})
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    
    return {"success": True, "profile": profile}

@api_router.put("/profiles/me")
async def update_my_profile(update_data: ProfileUpdate, current_user: dict = Depends(verify_token)):
    update_fields = {k: v for k, v in update_data.model_dump().items() if v is not None}
    
    if not update_fields:
        raise HTTPException(status_code=400, detail="No fields to update")
    
    update_fields['updated_at'] = datetime.now(timezone.utc).isoformat()
    
    result = await db.profiles.update_one(
        {"user_id": current_user['user_id']},
        {"$set": update_fields}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Profile not found")
    
    profile = await db.profiles.find_one({"user_id": current_user['user_id']}, {"_id": 0})
    
    return {"success": True, "message": "Profile updated successfully", "profile": profile}

@api_router.get("/employees")
async def get_all_employees(current_user: dict = Depends(is_admin_or_hr)):
    profiles = await db.profiles.find({}, {"_id": 0}).to_list(1000)
    
    employee_list = []
    for profile in profiles:
        user = await db.users.find_one({"user_id": profile['user_id']}, {"_id": 0, "password_hash": 0, "refresh_token_hash": 0})
        employee_list.append({
            **profile,
            "email": user.get('email'),
            "role": user.get('role'),
            "is_verified": user.get('is_verified')
        })
    
    return {"success": True, "employees": employee_list}

@api_router.get("/employees/{employee_id}")
async def get_employee_by_id(employee_id: str, current_user: dict = Depends(is_admin_or_hr)):
    profile = await db.profiles.find_one({"employee_id": employee_id}, {"_id": 0})
    if not profile:
        raise HTTPException(status_code=404, detail="Employee not found")
    
    user = await db.users.find_one({"user_id": profile['user_id']}, {"_id": 0, "password_hash": 0, "refresh_token_hash": 0})
    
    return {
        "success": True,
        "employee": {
            **profile,
            "email": user.get('email'),
            "role": user.get('role')
        }
    }

@api_router.put("/employees/{employee_id}")
async def update_employee(employee_id: str, update_data: AdminProfileUpdate, current_user: dict = Depends(is_admin_or_hr)):
    profile = await db.profiles.find_one({"employee_id": employee_id}, {"_id": 0})
    if not profile:
        raise HTTPException(status_code=404, detail="Employee not found")
    
    update_fields = {}
    if update_data.first_name:
        update_fields['first_name'] = update_data.first_name
    if update_data.last_name:
        update_fields['last_name'] = update_data.last_name
    if update_data.phone:
        update_fields['phone'] = update_data.phone
    if update_data.address:
        update_fields['address'] = update_data.address
    if update_data.job_title:
        update_fields['job_details.title'] = update_data.job_title
    if update_data.department:
        update_fields['job_details.department'] = update_data.department
    if update_data.basic_salary is not None:
        update_fields['salary_structure.basic'] = update_data.basic_salary
    if update_data.hra is not None:
        update_fields['salary_structure.hra'] = update_data.hra
    if update_data.allowances is not None:
        update_fields['salary_structure.allowances'] = update_data.allowances
    if update_data.deductions is not None:
        update_fields['salary_structure.deductions'] = update_data.deductions
    
    update_fields['updated_at'] = datetime.now(timezone.utc).isoformat()
    
    await db.profiles.update_one({"employee_id": employee_id}, {"$set": update_fields})
    
    audit = AuditLog(
        actor_id=current_user['user_id'],
        action="update_employee",
        entity_type="employee_profile",
        entity_id=employee_id,
        before=profile,
        after=update_fields
    )
    await db.audit_logs.insert_one(audit.model_dump())
    
    updated_profile = await db.profiles.find_one({"employee_id": employee_id}, {"_id": 0})
    
    return {"success": True, "message": "Employee updated successfully", "employee": updated_profile}

@api_router.post("/attendance/check-in")
async def check_in(current_user: dict = Depends(verify_token)):
    today = datetime.now(timezone.utc).date().isoformat()
    
    existing = await db.attendance.find_one({
        "employee_id": current_user['employee_id'],
        "date": today
    }, {"_id": 0})
    
    if existing and existing.get('check_in'):
        raise HTTPException(status_code=400, detail="Already checked in today")
    
    check_in_time = datetime.now(timezone.utc).isoformat()
    
    if existing:
        await db.attendance.update_one(
            {"attendance_id": existing['attendance_id']},
            {"$set": {"check_in": check_in_time, "status": AttendanceStatus.PRESENT, "updated_at": datetime.now(timezone.utc).isoformat()}}
        )
        attendance_id = existing['attendance_id']
    else:
        attendance = Attendance(
            employee_id=current_user['employee_id'],
            user_id=current_user['user_id'],
            date=today,
            check_in=check_in_time,
            status=AttendanceStatus.PRESENT,
            created_by=current_user['user_id']
        )
        await db.attendance.insert_one(attendance.model_dump())
        attendance_id = attendance.attendance_id
    
    record = await db.attendance.find_one({"attendance_id": attendance_id}, {"_id": 0})
    
    return {"success": True, "message": "Checked in successfully", "attendance": record}

@api_router.post("/attendance/check-out")
async def check_out(current_user: dict = Depends(verify_token)):
    today = datetime.now(timezone.utc).date().isoformat()
    
    attendance = await db.attendance.find_one({
        "employee_id": current_user['employee_id'],
        "date": today
    }, {"_id": 0})
    
    if not attendance or not attendance.get('check_in'):
        raise HTTPException(status_code=400, detail="No check-in found for today")
    
    if attendance.get('check_out'):
        raise HTTPException(status_code=400, detail="Already checked out")
    
    check_out_time = datetime.now(timezone.utc)
    check_in_time = datetime.fromisoformat(attendance['check_in'])
    
    total_minutes = int((check_out_time - check_in_time).total_seconds() / 60)
    
    await db.attendance.update_one(
        {"attendance_id": attendance['attendance_id']},
        {"$set": {
            "check_out": check_out_time.isoformat(),
            "total_minutes": total_minutes,
            "updated_at": datetime.now(timezone.utc).isoformat()
        }}
    )
    
    record = await db.attendance.find_one({"attendance_id": attendance['attendance_id']}, {"_id": 0})
    
    return {"success": True, "message": "Checked out successfully", "attendance": record}

@api_router.get("/attendance/me")
async def get_my_attendance(start_date: str = None, end_date: str = None, current_user: dict = Depends(verify_token)):
    query = {"employee_id": current_user['employee_id']}
    
    if start_date and end_date:
        query['date'] = {"$gte": start_date, "$lte": end_date}
    
    records = await db.attendance.find(query, {"_id": 0}).sort("date", -1).to_list(100)
    
    return {"success": True, "attendance": records}

@api_router.get("/attendance")
async def get_all_attendance(employee_id: str = None, start_date: str = None, end_date: str = None, current_user: dict = Depends(is_admin_or_hr)):
    query = {}
    
    if employee_id:
        query['employee_id'] = employee_id
    
    if start_date and end_date:
        query['date'] = {"$gte": start_date, "$lte": end_date}
    
    records = await db.attendance.find(query, {"_id": 0}).sort("date", -1).to_list(1000)
    
    return {"success": True, "attendance": records}

@api_router.put("/attendance/{attendance_id}")
async def update_attendance(attendance_id: str, status: AttendanceStatus, notes: str = None, current_user: dict = Depends(is_admin_or_hr)):
    await db.attendance.update_one(
        {"attendance_id": attendance_id},
        {"$set": {
            "status": status,
            "notes": notes,
            "updated_by": current_user['user_id'],
            "updated_at": datetime.now(timezone.utc).isoformat()
        }}
    )
    
    record = await db.attendance.find_one({"attendance_id": attendance_id}, {"_id": 0})
    
    return {"success": True, "message": "Attendance updated", "attendance": record}

@api_router.post("/leaves")
async def apply_leave(leave_data: LeaveRequestCreate, current_user: dict = Depends(verify_token)):
    leave = LeaveRequest(
        employee_id=current_user['employee_id'],
        user_id=current_user['user_id'],
        leave_type=leave_data.leave_type,
        start_date=leave_data.start_date,
        end_date=leave_data.end_date,
        remarks=leave_data.remarks,
        history=[LeaveHistory(
            action="applied",
            actor_id=current_user['user_id']
        )]
    )
    
    await db.leaves.insert_one(leave.model_dump())
    
    admin_users = await db.users.find({"role": {"$in": [UserRole.ADMIN, UserRole.HR]}}, {"_id": 0, "user_id": 1}).to_list(100)
    for admin in admin_users:
        notif = Notification(
            user_id=admin['user_id'],
            type="leave_request",
            title="New Leave Request",
            message=f"Employee {current_user['employee_id']} applied for {leave_data.leave_type} leave",
            metadata={"leave_id": leave.leave_id}
        )
        await db.notifications.insert_one(notif.model_dump())
        await emit_notification(admin['user_id'], notif.model_dump())
    
    return {"success": True, "message": "Leave request submitted", "leave": leave}

@api_router.get("/leaves/me")
async def get_my_leaves(current_user: dict = Depends(verify_token)):
    leaves = await db.leaves.find({"employee_id": current_user['employee_id']}, {"_id": 0}).sort("created_at", -1).to_list(100)
    return {"success": True, "leaves": leaves}

@api_router.get("/leaves")
async def get_all_leaves(status: str = None, current_user: dict = Depends(is_admin_or_hr)):
    query = {}
    if status:
        query['status'] = status
    
    leaves = await db.leaves.find(query, {"_id": 0}).sort("created_at", -1).to_list(1000)
    
    leave_list = []
    for leave in leaves:
        profile = await db.profiles.find_one({"employee_id": leave['employee_id']}, {"_id": 0, "first_name": 1, "last_name": 1})
        leave_list.append({
            **leave,
            "employee_name": f"{profile.get('first_name', '')} {profile.get('last_name', '')}" if profile else "Unknown"
        })
    
    return {"success": True, "leaves": leave_list}

@api_router.put("/leaves/{leave_id}")
async def update_leave(leave_id: str, action: LeaveAction, current_user: dict = Depends(is_admin_or_hr)):
    leave = await db.leaves.find_one({"leave_id": leave_id}, {"_id": 0})
    if not leave:
        raise HTTPException(status_code=404, detail="Leave request not found")
    
    history_entry = LeaveHistory(
        action=action.status,
        actor_id=current_user['user_id'],
        comment=action.comment
    )
    
    await db.leaves.update_one(
        {"leave_id": leave_id},
        {"$set": {
            "status": action.status,
            "approver_id": current_user['user_id'],
            "approver_comment": action.comment,
            "updated_at": datetime.now(timezone.utc).isoformat()
        },
        "$push": {"history": history_entry.model_dump()}}
    )
    
    user = await db.users.find_one({"employee_id": leave['employee_id']}, {"_id": 0, "email": 1})
    if user:
        await send_leave_notification(user['email'], action.status, action.comment)
    
    notif = Notification(
        user_id=leave['user_id'],
        type="leave_update",
        title=f"Leave Request {action.status.upper()}",
        message=f"Your leave request has been {action.status}",
        metadata={"leave_id": leave_id, "status": action.status}
    )
    await db.notifications.insert_one(notif.model_dump())
    await emit_notification(leave['user_id'], notif.model_dump())
    
    updated = await db.leaves.find_one({"leave_id": leave_id}, {"_id": 0})
    
    return {"success": True, "message": f"Leave {action.status}", "leave": updated}

@api_router.get("/payroll/me")
async def get_my_payroll(month: int = None, year: int = None, current_user: dict = Depends(verify_token)):
    query = {"employee_id": current_user['employee_id']}
    
    if month and year:
        query['month'] = month
        query['year'] = year
    
    payrolls = await db.payrolls.find(query, {"_id": 0}).sort([("year", -1), ("month", -1)]).to_list(100)
    
    return {"success": True, "payrolls": payrolls}

@api_router.get("/payroll")
async def get_all_payroll(employee_id: str = None, month: int = None, year: int = None, current_user: dict = Depends(is_admin_or_hr)):
    query = {}
    
    if employee_id:
        query['employee_id'] = employee_id
    if month:
        query['month'] = month
    if year:
        query['year'] = year
    
    payrolls = await db.payrolls.find(query, {"_id": 0}).sort([("year", -1), ("month", -1)]).to_list(1000)
    
    return {"success": True, "payrolls": payrolls}

@api_router.post("/payroll")
async def create_payroll(payroll_data: PayrollCreate, current_user: dict = Depends(is_admin_or_hr)):
    net_pay = payroll_data.basic + payroll_data.hra + payroll_data.allowances - payroll_data.deductions
    
    user = await db.users.find_one({"employee_id": payroll_data.employee_id}, {"_id": 0, "user_id": 1})
    if not user:
        raise HTTPException(status_code=404, detail="Employee not found")
    
    payroll = Payroll(
        employee_id=payroll_data.employee_id,
        user_id=user['user_id'],
        month=payroll_data.month,
        year=payroll_data.year,
        basic=payroll_data.basic,
        hra=payroll_data.hra,
        allowances=payroll_data.allowances,
        deductions=payroll_data.deductions,
        net_pay=net_pay,
        updated_by=current_user['user_id']
    )
    
    await db.payrolls.insert_one(payroll.model_dump())
    
    return {"success": True, "message": "Payroll created", "payroll": payroll}

@api_router.get("/notifications")
async def get_notifications(current_user: dict = Depends(verify_token)):
    notifications = await db.notifications.find({"user_id": current_user['user_id']}, {"_id": 0}).sort("created_at", -1).to_list(100)
    
    return {"success": True, "notifications": notifications}

@api_router.put("/notifications/{notification_id}/read")
async def mark_notification_read(notification_id: str, current_user: dict = Depends(verify_token)):
    await db.notifications.update_one(
        {"notification_id": notification_id, "user_id": current_user['user_id']},
        {"$set": {"read_at": datetime.now(timezone.utc).isoformat()}}
    )
    
    return {"success": True, "message": "Notification marked as read"}

@api_router.post("/upload")
async def upload_file(file: UploadFile = File(...), current_user: dict = Depends(verify_token)):
    file_path = UPLOAD_DIR / f"{current_user['user_id']}_{file.filename}"
    
    with open(file_path, "wb") as f:
        content = await file.read()
        f.write(content)
    
    return {
        "success": True,
        "url": f"/api/files/{file_path.name}",
        "filename": file.filename
    }

@api_router.get("/files/{filename}")
async def get_file(filename: str):
    file_path = UPLOAD_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    
    return FileResponse(file_path)

@api_router.get("/reports/attendance")
async def get_attendance_report(employee_id: str = None, start_date: str = None, end_date: str = None, current_user: dict = Depends(is_admin_or_hr)):
    query = {}
    
    if employee_id:
        query['employee_id'] = employee_id
    
    if start_date and end_date:
        query['date'] = {"$gte": start_date, "$lte": end_date}
    
    records = await db.attendance.find(query, {"_id": 0}).sort("date", -1).to_list(1000)
    
    stats = {
        "total_days": len(records),
        "present": sum(1 for r in records if r['status'] == AttendanceStatus.PRESENT),
        "absent": sum(1 for r in records if r['status'] == AttendanceStatus.ABSENT),
        "half_day": sum(1 for r in records if r['status'] == AttendanceStatus.HALF_DAY),
        "leave": sum(1 for r in records if r['status'] == AttendanceStatus.LEAVE),
        "total_hours": sum(r.get('total_minutes', 0) for r in records) / 60
    }
    
    return {"success": True, "records": records, "stats": stats}

app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
