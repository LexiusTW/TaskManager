from typing import Optional, List
from pydantic import BaseModel
from datetime import date
from enum import Enum

class TaskPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

class TaskCategoryColor(str, Enum):
    BLUE = "blue"
    GREEN = "green"
    PURPLE = "purple"
    ORANGE = "orange"
    RED = "red"

class TaskStatus(str, Enum):
    NEW = "new"
    IN_PROGRESS = "in_progress"
    REVIEW = "review"
    COMPLETED = "completed"

class TaskBase(BaseModel):
    title: str
    description: Optional[str] = None
    employee_id: int 
    deadline: Optional[date] = None
    priority: TaskPriority = TaskPriority.LOW
    category_color: TaskCategoryColor = TaskCategoryColor.BLUE
    
class TaskCreate(TaskBase):
    status: TaskStatus = TaskStatus.NEW
    send_notification: bool = False

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    employee_id: Optional[int] = None
    deadline: Optional[date] = None
    priority: Optional[TaskPriority] = None
    category_color: Optional[TaskCategoryColor] = None
    status: Optional[TaskStatus] = None

class TaskInDB(TaskBase):
    id: int
    status: TaskStatus

    class Config:
        from_attributes = True
