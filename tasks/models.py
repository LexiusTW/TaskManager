from sqlalchemy import Column, Integer, String, ForeignKey, Date
from sqlalchemy import Enum as SQLAlchemyEnum
from database.db import Base
from .shcemas import TaskPriority, TaskCategoryColor, TaskStatus

class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String, nullable=False)
    description = Column(String, nullable=False)
    employee_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    deadline = Column(Date, nullable=True)
    priority = Column(SQLAlchemyEnum(TaskPriority), default=TaskPriority.LOW, nullable=False)
    category_color = Column(SQLAlchemyEnum(TaskCategoryColor), default=TaskCategoryColor.BLUE, nullable=False)
    status = Column(SQLAlchemyEnum(TaskStatus), default=TaskStatus.NEW, nullable=False)