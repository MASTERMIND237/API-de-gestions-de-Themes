from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models import User, RoleEnum
from app.schemas import UserRegister, UserLogin, UserResponse
from app.auth import get_password_hash, verify_password, create_access_token, require_admin
import os

router = APIRouter()

@router.post("/register", response_model=UserResponse)
async def register(user_data: UserRegister, db: AsyncSession = Depends(get_db)):
    # Vérifier si l'utilisateur existe déjà
    result = await db.execute(
        select(User).where(User.nom == user_data.nom, User.prenom == user_data.prenom)
    )
    existing_user = result.scalar_one_or_none()
    if existing_user:
        raise HTTPException(status_code=400, detail="Cet utilisateur existe déjà")
    
    # Vérifier le mot de passe admin pour les rôles spéciaux
    if user_data.role in [RoleEnum.gestionnaire, RoleEnum.admin]:
        admin_password = os.getenv("ADMIN_PASSWORD")
        if not user_data.mot_de_passe or user_data.mot_de_passe != admin_password:
            raise HTTPException(status_code=403, detail="Mot de passe administrateur incorrect")
        hashed_password = get_password_hash(user_data.mot_de_passe)
    else:
        hashed_password = None
    
    # Créer l'utilisateur
    new_user = User(
        nom=user_data.nom,
        prenom=user_data.prenom,
        role=user_data.role,
        mot_de_passe_hash=hashed_password
    )
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    
    return new_user

@router.post("/login")
async def login(user_data: UserLogin, db: AsyncSession = Depends(get_db)):
    # Chercher l'utilisateur
    result = await db.execute(
        select(User).where(User.nom == user_data.nom, User.prenom == user_data.prenom)
    )
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(status_code=401, detail="Utilisateur non trouvé")
    
    # Vérifier le mot de passe pour gestionnaire/admin
    if user.role in [RoleEnum.gestionnaire, RoleEnum.admin]:
        if not user_data.mot_de_passe or not verify_password(user_data.mot_de_passe, user.mot_de_passe_hash):
            raise HTTPException(status_code=401, detail="Mot de passe incorrect")
    
    # Créer le token
    token = create_access_token({"user_id": user.id, "role": user.role.value})
    
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "nom": user.nom,
            "prenom": user.prenom,
            "role": user.role.value
        }
    }

@router.post("/create-admin")
async def create_admin(db: AsyncSession = Depends(get_db)):
    """Route spéciale pour créer le premier admin (à désactiver après usage)"""
    admin_password = os.getenv("ADMIN_PASSWORD")
    
    # Vérifier si admin existe déjà
    result = await db.execute(select(User).where(User.role == RoleEnum.admin))
    existing_admin = result.scalar_one_or_none()
    if existing_admin:
        raise HTTPException(status_code=400, detail="Un admin existe déjà")
    
    admin = User(
        nom="Admin",
        prenom="System",
        role=RoleEnum.admin,
        mot_de_passe_hash=get_password_hash(admin_password)
    )
    db.add(admin)
    await db.commit()
    
    return {"message": "Admin créé avec succès"}