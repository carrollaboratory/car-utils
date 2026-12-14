"""A tiny model in the style of LinkML's gen-sqla output: mixed-case table
names, a generated link table with a mixed-case backref column, a native
enum, an autoincrement integer PK, and a FK the ORM relationship follows."""

from sqlalchemy import Column, ForeignKey
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.sql.sqltypes import Enum, Integer, Text

Base = declarative_base()
metadata = Base.metadata


class AccessPolicy(Base):
    __tablename__ = "AccessPolicy"

    access_policy_id = Column(Text(), primary_key=True, nullable=False)
    data_use_permission = Column(
        Enum("DUO:0000004", "DUO:0000006", name="EnumDataUsePermission"),
        nullable=False,
    )


class Investigator(Base):
    __tablename__ = "Investigator"

    id = Column(Integer(), primary_key=True, autoincrement=True, nullable=False)
    name = Column(Text())


class Study(Base):
    __tablename__ = "Study"

    study_id = Column(Text(), primary_key=True, nullable=False)
    access_policy_id = Column(Text(), ForeignKey("AccessPolicy.access_policy_id"))
    study_code = Column(Text(), nullable=False)

    program = relationship("StudyProgram")


class StudyProgram(Base):
    __tablename__ = "Study_program"

    Study_study_id = Column(Text(), ForeignKey("Study.study_id"), primary_key=True)
    program = Column(Text(), primary_key=True, nullable=False)
