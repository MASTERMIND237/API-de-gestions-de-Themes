from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List
from enum import Enum

class RoleEnum(str, Enum):
    user = "user"
    gestionnaire = "gestionnaire"
    admin = "admin"

class ModeAttributionEnum(str, Enum):
    personne = "personne"
    groupe = "groupe"

# ----- AUTH -----
class UserRegister(BaseModel):
    nom: str
    prenom: str
    role: RoleEnum = RoleEnum.user
    mot_de_passe: Optional[str] = None  # Pour gestionnaire/admin

class UserLogin(BaseModel):
    nom: str
    prenom: str
    mot_de_passe: Optional[str] = None

class UserResponse(BaseModel):
    id: int
    nom: str
    prenom: str
    role: RoleEnum
    date_inscription: datetime

# ----- THEMES -----
class ThemeCreate(BaseModel):
    intitule: str
    taille_min: int = Field(default=1, ge=1)
    taille_max: int = Field(default=5, ge=1)
    taille_defaut: int = Field(default=3, ge=1)

class ThemeResponse(BaseModel):
    id: int
    intitule: str
    taille_min: int
    taille_max: int
    taille_defaut: int
    participants_actuels: int = 0

# ----- AFFECTATION -----
class AffectationResponse(BaseModel):
    user_id: int
    user_nom: str
    user_prenom: str
    theme_id: int
    theme_intitule: str
    date_attribution: datetime

class AttributionStatusResponse(BaseModel):
    is_locked: bool
    mode: ModeAttributionEnum
    total_users: int
    total_themes: int
    affectations_count: int

# ----- CONFIG -----
class ConfigUpdate(BaseModel):
    mode_attribution: ModeAttributionEnum