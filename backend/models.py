from pydantic import BaseModel, EmailStr, Field, ConfigDict, field_validator
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
from enum import Enum
import uuid

class UserRole(str, Enum):
    ADMIN = "admin"
    HR = "hr"
    EMPLOYEE = "employee"

class LeaveType(str, Enum):
    PAID = "paid"
    SICK = "sick"
    UNPAID = "unpaid"

class LeaveStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"

class AttendanceStatus(str, Enum):
    PRESENT = "present"
    ABSENT = "absent"
    HALF_DAY = "half_day"
    LEAVE = "leave"

class EmergencyContact(BaseModel):
    name: str
    relationship: str
    phone: str

class JobDetails(BaseModel):
    title: str
    department: str
    joining_date: str
    employment_type: str = "full-time"
    manager: Optional[str] = None

class SalaryStructure(BaseModel):
    basic: float
    hra: float = 0
    allowances: float = 0
    deductions: float = 0

    def calculate_net(self) -> float:
        return self.basic + self.hra + self.allowances - self.deductions

class Document(BaseModel):
    name: str
    url: str
    uploaded_at: str

class User(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    user_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    employee_id: str
    email: EmailStr
    password_hash: str
    role: UserRole = UserRole.EMPLOYEE
    is_verified: bool = False
    verification_token: Optional[str] = None
    reset_token: Optional[str] = None
    reset_token_expires: Optional[str] = None
    last_login: Optional[str] = None
    refresh_token_hash: Optional[str] = None
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

class UserCreate(BaseModel):
    employee_id: str
    email: EmailStr
    password: str
    role: Optional[UserRole] = UserRole.EMPLOYEE

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class EmployeeProfile(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    profile_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    employee_id: str
    first_name: str
    last_name: str
    phone: str
    address: str
    profile_picture: Optional[str] = None
    job_details: JobDetails
    salary_structure: SalaryStructure
    documents: List[Document] = []
    emergency_contact: EmergencyContact
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

class ProfileCreate(BaseModel):
    first_name: str
    last_name: str
    phone: str
    address: str
    job_title: str
    department: str
    joining_date: str
    basic_salary: float
    emergency_contact_name: str
    emergency_contact_relationship: str
    emergency_contact_phone: str

class ProfileUpdate(BaseModel):
    phone: Optional[str] = None
    address: Optional[str] = None
    profile_picture: Optional[str] = None

class AdminProfileUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    job_title: Optional[str] = None
    department: Optional[str] = None
    basic_salary: Optional[float] = None
    hra: Optional[float] = None
    allowances: Optional[float] = None
    deductions: Optional[float] = None

class Attendance(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    attendance_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    employee_id: str
    user_id: str
    date: str
    check_in: Optional[str] = None
    check_out: Optional[str] = None
    status: AttendanceStatus
    total_minutes: int = 0
    notes: Optional[str] = None
    created_by: str
    updated_by: Optional[str] = None
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

class CheckInOut(BaseModel):
    action: str

class LeaveHistory(BaseModel):
    action: str
    actor_id: str
    comment: Optional[str] = None
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

class LeaveRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    leave_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    employee_id: str
    user_id: str
    leave_type: LeaveType
    start_date: str
    end_date: str
    remarks: Optional[str] = None
    status: LeaveStatus = LeaveStatus.PENDING
    approver_id: Optional[str] = None
    approver_comment: Optional[str] = None
    history: List[LeaveHistory] = []
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

class LeaveRequestCreate(BaseModel):
    leave_type: LeaveType
    start_date: str
    end_date: str
    remarks: Optional[str] = None

class LeaveAction(BaseModel):
    status: LeaveStatus
    comment: Optional[str] = None

class Payroll(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    payroll_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    employee_id: str
    user_id: str
    month: int
    year: int
    basic: float
    hra: float = 0
    allowances: float = 0
    deductions: float = 0
    net_pay: float
    generated_slip_url: Optional[str] = None
    updated_by: Optional[str] = None
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

class PayrollCreate(BaseModel):
    employee_id: str
    month: int
    year: int
    basic: float
    hra: float = 0
    allowances: float = 0
    deductions: float = 0

class Notification(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    notification_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    type: str
    title: str
    message: str
    read_at: Optional[str] = None
    metadata: Dict[str, Any] = {}
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

class AuditLog(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    log_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    actor_id: str
    action: str
    entity_type: str
    entity_id: str
    before: Optional[Dict[str, Any]] = None
    after: Optional[Dict[str, Any]] = None
    ip: Optional[str] = None
    user_agent: Optional[str] = None
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
