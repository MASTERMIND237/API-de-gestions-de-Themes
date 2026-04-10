from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List
from app.database import get_db
from app.models import Config, Theme, Affectation, User, ModeAttributionEnum
from app.schemas import ConfigUpdate, AttributionStatusResponse, AffectationResponse
from app.auth import require_gestionnaire, get_current_user
from app.utils.allocation import auto_allocate_all_users, allocate_progressive

router = APIRouter()

@router.post("/lock-and-allocate", dependencies=[Depends(require_gestionnaire)])
async def lock_and_allocate(
    config_update: ConfigUpdate,
    db: AsyncSession = Depends(get_db)
):
    """
    Le gestionnaire verrouille l'attribution et lance l'attribution initiale
    """
    # Vérifier qu'il y a des thèmes
    themes_result = await db.execute(select(Theme))
    themes = themes_result.scalars().all()
    
    if not themes:
        raise HTTPException(status_code=400, detail="Aucun thème enregistré")
    
    # Mettre à jour la configuration
    config_result = await db.execute(select(Config).where(Config.id == 1))
    config = config_result.scalar_one_or_none()
    
    if not config:
        config = Config(id=1)
        db.add(config)
    
    config.mode_attribution = config_update.mode_attribution
    config.attribution_verrouillee = True
    
    await db.commit()
    
    # Lancer l'attribution initiale
    result = await auto_allocate_all_users(db)
    
    return result

@router.post("/allocate-new-user")
async def allocate_new_user(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Attribution progressive pour un nouvel utilisateur (appelé auto après inscription)
    """
    # Vérifier si l'utilisateur a déjà un thème
    existing_result = await db.execute(
        select(Affectation).where(Affectation.user_id == current_user.id)
    )
    existing = existing_result.scalar_one_or_none()
    
    if existing:
        return {"message": "Utilisateur déjà affecté", "theme_id": existing.theme_id}
    
    # Vérifier si l'attribution est verrouillée
    config_result = await db.execute(select(Config).where(Config.id == 1))
    config = config_result.scalar_one_or_none()
    
    if not config or not config.attribution_verrouillee:
        return {"message": "L'attribution n'a pas encore commencé", "theme_id": None}
    
    # Attribution progressive
    theme_id = await allocate_progressive(db, current_user.id)
    
    if theme_id:
        # Récupérer l'intitulé du thème
        theme_result = await db.execute(select(Theme).where(Theme.id == theme_id))
        theme = theme_result.scalar_one()
        return {"message": "Thème attribué", "theme_id": theme_id, "theme_intitule": theme.intitule}
    else:
        return {"message": "Plus de places disponibles", "theme_id": None}

@router.get("/status", response_model=AttributionStatusResponse)
async def get_attribution_status(
    db: AsyncSession = Depends(get_db)
):
    """Vérifier si l'attribution a commencé"""
    config_result = await db.execute(select(Config).where(Config.id == 1))
    config = config_result.scalar_one_or_none()
    
    # Compter les utilisateurs (simples users)
    users_result = await db.execute(select(func.count(User.id)).where(User.role == "user"))
    total_users = users_result.scalar()
    
    # Compter les thèmes
    themes_result = await db.execute(select(func.count(Theme.id)))
    total_themes = themes_result.scalar()
    
    # Compter les affectations
    affectations_result = await db.execute(select(func.count(Affectation.id)))
    affectations_count = affectations_result.scalar()
    
    return AttributionStatusResponse(
        is_locked=config.attribution_verrouillee if config else False,
        mode=config.mode_attribution if config else ModeAttributionEnum.personne,
        total_users=total_users or 0,
        total_themes=total_themes or 0,
        affectations_count=affectations_count or 0
    )

@router.get("/my-theme")
async def get_my_theme(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Un utilisateur consulte son thème"""
    result = await db.execute(
        select(Affectation).where(Affectation.user_id == current_user.id)
    )
    affectation = result.scalar_one_or_none()
    
    if not affectation:
        return {"has_theme": False, "theme": None}
    
    theme_result = await db.execute(select(Theme).where(Theme.id == affectation.theme_id))
    theme = theme_result.scalar_one()
    
    return {
        "has_theme": True,
        "theme": {
            "id": theme.id,
            "intitule": theme.intitule
        },
        "date_attribution": affectation.date_attribution
    }

@router.get("/all", response_model=List[AffectationResponse])
async def get_all_affectations(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Consulter la liste complète des attributions (visible par tous)"""
    result = await db.execute(
        select(Affectation, User, Theme)
        .join(User, Affectation.user_id == User.id)
        .join(Theme, Affectation.theme_id == Theme.id)
    )
    rows = result.all()
    
    return [
        AffectationResponse(
            user_id=row.User.id,
            user_nom=row.User.nom,
            user_prenom=row.User.prenom,
            theme_id=row.Theme.id,
            theme_intitule=row.Theme.intitule,
            date_attribution=row.Affectation.date_attribution
        )
        for row in rows
    ]

@router.get("/group/{theme_id}")
async def get_theme_group(
    theme_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Voir tous les membres d'un même groupe (même thème)"""
    result = await db.execute(
        select(User)
        .join(Affectation, Affectation.user_id == User.id)
        .where(Affectation.theme_id == theme_id)
    )
    users = result.scalars().all()
    
    theme_result = await db.execute(select(Theme).where(Theme.id == theme_id))
    theme = theme_result.scalar_one()
    
    return {
        "theme": {
            "id": theme.id,
            "intitule": theme.intitule
        },
        "participants": [
            {"id": u.id, "nom": u.nom, "prenom": u.prenom}
            for u in users
        ],
        "total": len(users)
    }