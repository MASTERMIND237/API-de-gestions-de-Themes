from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from app.database import get_db
from app.models import User, RoleEnum
from app.schemas import UserResponse
from app.auth import require_admin, require_gestionnaire

router = APIRouter()

@router.get("/", response_model=List[UserResponse], dependencies=[Depends(require_gestionnaire)])
async def get_all_users(db: AsyncSession = Depends(get_db)):
    """Liste tous les utilisateurs (gestionnaire/admin seulement)"""
    result = await db.execute(select(User))
    users = result.scalars().all()
    return users

@router.get("/pending", dependencies=[Depends(require_gestionnaire)])
async def get_pending_users(db: AsyncSession = Depends(get_db)):
    """Utilisateurs sans thème attribué"""
    from app.models import Affectation
    result = await db.execute(
        select(User)
        .outerjoin(Affectation, User.id == Affectation.user_id)
        .where(Affectation.id == None, User.role == RoleEnum.user)
    )
    users = result.scalars().all()
    
    return [
        {"id": u.id, "nom": u.nom, "prenom": u.prenom}
        for u in users
    ]

@router.delete("/{user_id}", dependencies=[Depends(require_admin)])
async def delete_user(user_id: int, db: AsyncSession = Depends(get_db)):
    """Supprimer un utilisateur (admin seulement)"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(status_code=404, detail="Utilisateur non trouvé")
    
    # Supprimer d'abord ses affectations
    from app.models import Affectation
    await db.execute(Affectation.__table__.delete().where(Affectation.user_id == user_id))
    
    await db.delete(user)
    await db.commit()
    
    return {"message": "Utilisateur supprimé"}