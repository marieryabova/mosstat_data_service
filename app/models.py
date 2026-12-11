# app/models.py
from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    Numeric,
    Date,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    func,
)
from app.db import Base


class Indicator(Base):
    __tablename__ = "indicator"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    unit = Column(String(64), nullable=False)
    category = Column(String(32), nullable=False)
    frequency = Column(String(16), nullable=False, default="yearly")


class DiseaseClass(Base):
    __tablename__ = "disease_class"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    is_total = Column(Boolean, nullable=False, default=False)


class IPC(Base):
    __tablename__ = "ipc"
    __table_args__ = (UniqueConstraint("year", "month", "ipc_type", name="uq_ipc"),)

    id = Column(Integer, primary_key=True, index=True)
    year = Column(Integer, nullable=False)
    month = Column(Integer, nullable=False)
    ipc_type = Column(String(16), nullable=False)
    value = Column(Numeric(10, 4), nullable=False)


class FactYearly(Base):
    __tablename__ = "fact_yearly"
    __table_args__ = (UniqueConstraint("indicator_id", "year", name="uq_fact_yearly"),)

    id = Column(Integer, primary_key=True, index=True)
    indicator_id = Column(
        Integer, ForeignKey("indicator.id", ondelete="RESTRICT"), nullable=False
    )
    year = Column(Integer, nullable=False)
    value = Column(Numeric(18, 4), nullable=False)
    is_preliminary = Column(Boolean, nullable=False, default=False)


class Disease(Base):
    __tablename__ = "disease"
    __table_args__ = (
        UniqueConstraint("disease_class_id", "year", "measure_type", name="uq_disease"),
    )

    id = Column(Integer, primary_key=True, index=True)
    disease_class_id = Column(
        Integer, ForeignKey("disease_class.id", ondelete="RESTRICT"), nullable=False
    )
    year = Column(Integer, nullable=False)
    measure_type = Column(String(16), nullable=False)
    value = Column(Numeric(18, 4), nullable=False)


class MedicalStaff(Base):
    __tablename__ = "medical_staff"
    __table_args__ = (
        UniqueConstraint("staff_type", "year", "measure_type", name="uq_medical_staff"),
    )

    id = Column(Integer, primary_key=True, index=True)
    staff_type = Column(String(16), nullable=False)
    year = Column(Integer, nullable=False)
    measure_type = Column(String(16), nullable=False)
    value = Column(Numeric(18, 4), nullable=False)


class DataLoadLog(Base):
    __tablename__ = "data_load_log"

    id = Column(Integer, primary_key=True, index=True)
    loaded_at = Column(DateTime(timezone=True), server_default=func.now())
    source = Column(String(32), nullable=False)
    status = Column(String(16), nullable=False)
    indicator_code = Column(String(64), nullable=True)
    period_from = Column(Date, nullable=True)
    period_to = Column(Date, nullable=True)
    rows_inserted = Column(Integer, nullable=False, default=0)
    error_message = Column(String, nullable=True)
