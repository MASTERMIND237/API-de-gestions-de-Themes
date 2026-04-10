from sqlalchemy import String, Integer, Enum, Boolean, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from datetime import datetime
from app.database import Base
import enum

class RoleEnum(str, enum.Enum):
    user = "user"
    gestionnaire = "gestionnaire"
    admin = "admin"

class ModeAttributionEnum(str, enum.Enum):
    personne = "personne"
    groupe = "groupe"

class User(Base):
    __tablename__ = "users"
    
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    nom: Mapped[str] = mapped_column(String(100))
    prenom: Mapped[str] = mapped_column(String(100))
    role: Mapped[RoleEnum] = mapped_column(Enum(RoleEnum), default=RoleEnum.user)
    mot_de_passe_hash: Mapped[str] = mapped_column(String(255), nullable=True)
    date_inscription: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    
    # Relations
    affectation: Mapped["Affectation"] = relationship(back_populates="user", uselist=False)

class Theme(Base):
    __tablename__ = "themes"
    
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    intitule: Mapped[str] = mapped_column(String(255))
    taille_min: Mapped[int] = mapped_column(Integer, default=1)
    taille_max: Mapped[int] = mapped_column(Integer, default=5)
    taille_defaut: Mapped[int] = mapped_column(Integer, default=3)
    
    # Relations
    affectations: Mapped[list["Affectation"]] = relationship(back_populates="theme")

class Affectation(Base):
    __tablename__ = "affectations"
    __table_args__ = (UniqueConstraint("user_id", name="unique_user_affectation"),)
    
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    theme_id: Mapped[int] = mapped_column(ForeignKey("themes.id"))
    date_attribution: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    
    # Relations
    user: Mapped["User"] = relationship(back_populates="affectation")
    theme: Mapped["Theme"] = relationship(back_populates="affectations")

class Config(Base):
    __tablename__ = "config"
    __table_args__ = (UniqueConstraint("id", name="unique_config"),)
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    mode_attribution: Mapped[ModeAttributionEnum] = mapped_column(Enum(ModeAttributionEnum), default=ModeAttributionEnum.personne)
    attribution_verrouillee: Mapped[bool] = mapped_column(Boolean, default=False)