import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from datetime import datetime, timezone, timedelta
import os
from dotenv import load_dotenv
from pathlib import Path
from models import (
    User, UserRole, EmployeeProfile, JobDetails, SalaryStructure, EmergencyContact,
    Attendance, AttendanceStatus, LeaveRequest, LeaveType, LeaveStatus, LeaveHistory,
    Payroll
)
from utils import hash_password
import uuid

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

mongo_url = os.environ['MONGO_URL']
db_name = os.environ['DB_NAME']

async def seed_database():
    client = AsyncIOMotorClient(mongo_url)
    db = client[db_name]
    
    print("Clearing existing data...")
    await db.users.delete_many({})
    await db.profiles.delete_many({})
    await db.attendance.delete_many({})
    await db.leaves.delete_many({})
    await db.payrolls.delete_many({})
    await db.notifications.delete_many({})
    await db.audit_logs.delete_many({})
    
    print("Creating admin user...")
    admin_user = User(
        employee_id="EMP001",
        email="admin@dayflow.com",
        password_hash=hash_password("Admin@123"),
        role=UserRole.ADMIN,
        is_verified=True
    )
    await db.users.insert_one(admin_user.model_dump())
    
    admin_profile = EmployeeProfile(
        user_id=admin_user.user_id,
        employee_id="EMP001",
        first_name="Admin",
        last_name="User",
        phone="+1234567890",
        address="123 Admin Street, City, State",
        job_details=JobDetails(
            title="HR Manager",
            department="Human Resources",
            joining_date="2020-01-01",
            employment_type="full-time"
        ),
        salary_structure=SalaryStructure(
            basic=80000,
            hra=20000,
            allowances=10000,
            deductions=5000
        ),
        emergency_contact=EmergencyContact(
            name="Emergency Contact",
            relationship="Spouse",
            phone="+1234567891"
        )
    )
    await db.profiles.insert_one(admin_profile.model_dump())
    
    print("Creating employee users...")
    employees_data = [
        {
            "employee_id": "EMP002",
            "email": "john.doe@dayflow.com",
            "first_name": "John",
            "last_name": "Doe",
            "phone": "+1234567892",
            "address": "456 Employee Lane, City, State",
            "job_title": "Software Engineer",
            "department": "Engineering",
            "joining_date": "2022-03-15",
            "basic_salary": 60000
        },
        {
            "employee_id": "EMP003",
            "email": "jane.smith@dayflow.com",
            "first_name": "Jane",
            "last_name": "Smith",
            "phone": "+1234567893",
            "address": "789 Worker Road, City, State",
            "job_title": "Product Manager",
            "department": "Product",
            "joining_date": "2021-06-20",
            "basic_salary": 70000
        },
        {
            "employee_id": "EMP004",
            "email": "mike.johnson@dayflow.com",
            "first_name": "Mike",
            "last_name": "Johnson",
            "phone": "+1234567894",
            "address": "321 Staff Avenue, City, State",
            "job_title": "Designer",
            "department": "Design",
            "joining_date": "2023-01-10",
            "basic_salary": 55000
        }
    ]
    
    employee_users = []
    for emp_data in employees_data:
        emp_user = User(
            employee_id=emp_data["employee_id"],
            email=emp_data["email"],
            password_hash=hash_password("Employee@123"),
            role=UserRole.EMPLOYEE,
            is_verified=True
        )
        await db.users.insert_one(emp_user.model_dump())
        employee_users.append(emp_user)
        
        emp_profile = EmployeeProfile(
            user_id=emp_user.user_id,
            employee_id=emp_data["employee_id"],
            first_name=emp_data["first_name"],
            last_name=emp_data["last_name"],
            phone=emp_data["phone"],
            address=emp_data["address"],
            job_details=JobDetails(
                title=emp_data["job_title"],
                department=emp_data["department"],
                joining_date=emp_data["joining_date"],
                employment_type="full-time"
            ),
            salary_structure=SalaryStructure(
                basic=emp_data["basic_salary"],
                hra=emp_data["basic_salary"] * 0.3,
                allowances=5000,
                deductions=2000
            ),
            emergency_contact=EmergencyContact(
                name=f"{emp_data['first_name']}'s Emergency",
                relationship="Family",
                phone=emp_data["phone"]
            )
        )
        await db.profiles.insert_one(emp_profile.model_dump())
    
    print("Creating sample attendance records...")
    today = datetime.now(timezone.utc).date()
    for i in range(7):
        date = (today - timedelta(days=i)).isoformat()
        
        for emp in employee_users:
            check_in = (datetime.now(timezone.utc) - timedelta(days=i, hours=9)).isoformat()
            check_out = (datetime.now(timezone.utc) - timedelta(days=i, hours=17)).isoformat()
            
            attendance = Attendance(
                employee_id=emp.employee_id,
                user_id=emp.user_id,
                date=date,
                check_in=check_in,
                check_out=check_out,
                status=AttendanceStatus.PRESENT if i < 5 else AttendanceStatus.LEAVE,
                total_minutes=480,
                created_by=emp.user_id
            )
            await db.attendance.insert_one(attendance.model_dump())
    
    print("Creating sample leave requests...")
    for emp in employee_users[:2]:
        leave = LeaveRequest(
            employee_id=emp.employee_id,
            user_id=emp.user_id,
            leave_type=LeaveType.PAID,
            start_date=(today + timedelta(days=5)).isoformat(),
            end_date=(today + timedelta(days=7)).isoformat(),
            remarks="Personal work",
            status=LeaveStatus.PENDING,
            history=[LeaveHistory(action="applied", actor_id=emp.user_id)]
        )
        await db.leaves.insert_one(leave.model_dump())
    
    approved_leave = LeaveRequest(
        employee_id=employee_users[2].employee_id,
        user_id=employee_users[2].user_id,
        leave_type=LeaveType.SICK,
        start_date=(today - timedelta(days=2)).isoformat(),
        end_date=(today - timedelta(days=1)).isoformat(),
        remarks="Sick leave",
        status=LeaveStatus.APPROVED,
        approver_id=admin_user.user_id,
        approver_comment="Approved",
        history=[
            LeaveHistory(action="applied", actor_id=employee_users[2].user_id),
            LeaveHistory(action="approved", actor_id=admin_user.user_id, comment="Approved")
        ]
    )
    await db.leaves.insert_one(approved_leave.model_dump())
    
    print("Creating sample payroll records...")
    current_month = datetime.now(timezone.utc).month
    current_year = datetime.now(timezone.utc).year
    
    for emp in employee_users:
        profile = await db.profiles.find_one({"employee_id": emp.employee_id}, {"_id": 0})
        salary = profile['salary_structure']
        
        payroll = Payroll(
            employee_id=emp.employee_id,
            user_id=emp.user_id,
            month=current_month - 1 if current_month > 1 else 12,
            year=current_year if current_month > 1 else current_year - 1,
            basic=salary['basic'],
            hra=salary['hra'],
            allowances=salary['allowances'],
            deductions=salary['deductions'],
            net_pay=salary['basic'] + salary['hra'] + salary['allowances'] - salary['deductions'],
            updated_by=admin_user.user_id
        )
        await db.payrolls.insert_one(payroll.model_dump())
    
    print("Database seeded successfully!")
    print("\nLogin credentials:")
    print("Admin: admin@dayflow.com / Admin@123")
    print("Employee 1: john.doe@dayflow.com / Employee@123")
    print("Employee 2: jane.smith@dayflow.com / Employee@123")
    print("Employee 3: mike.johnson@dayflow.com / Employee@123")
    
    client.close()

if __name__ == "__main__":
    asyncio.run(seed_database())
