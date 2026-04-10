import random
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.models import User, Theme, Affectation, Config, RoleEnum, ModeAttributionEnum

async def auto_allocate_all_users(db: AsyncSession):
    """
    Algorithme d'attribution progressive aléatoire
    """
    # Récupérer la configuration
    config_result = await db.execute(select(Config).where(Config.id == 1))
    config = config_result.scalar_one_or_none()
    
    if not config or not config.attribution_verrouillee:
        return {"error": "L'attribution n'est pas encore verrouillée"}
    
    # Récupérer tous les users (sauf gestionnaires et admin)
    users_result = await db.execute(
        select(User).where(User.role == RoleEnum.user)
    )
    users = users_result.scalars().all()
    
    # Récupérer les thèmes
    themes_result = await db.execute(select(Theme))
    themes = themes_result.scalars().all()
    
    if not themes:
        return {"error": "Aucun thème n'a été enregistré"}
    
    # Nettoyer les anciennes affectations
    await db.execute(Affectation.__table__.delete())
    
    # Mode "personne" : chaque user a un thème différent
    if config.mode_attribution == ModeAttributionEnum.personne:
        await allocate_personne_mode(db, users, themes)
    
    # Mode "groupe" : répartition en groupes aléatoires
    else:
        await allocate_groupe_mode(db, users, themes)
    
    await db.commit()
    
    return {"message": "Attribution terminée", "total_users": len(users)}

async def allocate_personne_mode(db: AsyncSession, users: list, themes: list):
    """Mode personne : un thème par personne, équilibrage aléatoire"""
    # Créer une liste cyclique des thèmes (répétés selon taille_max)
    theme_pool = []
    for theme in themes:
        theme_pool.extend([theme.id] * theme.taille_max)
    
    # Mélanger
    random.shuffle(theme_pool)
    random.shuffle(users)
    
    # Attribuer
    for i, user in enumerate(users):
        if i < len(theme_pool):
            affectation = Affectation(
                user_id=user.id,
                theme_id=theme_pool[i]
            )
            db.add(affectation)

async def allocate_groupe_mode(db: AsyncSession, users: list, themes: list):
    """Mode groupe : répartition équilibrée en groupes aléatoires"""
    random.shuffle(users)
    random.shuffle(themes)
    
    # Calculer la capacité totale
    total_capacity = sum(theme.taille_max for theme in themes)
    total_users = len(users)
    
    if total_users > total_capacity:
        # Pas assez de places, on étend jusqu'à taille_max
        pass
    
    # Distribution progressive
    user_index = 0
    for theme in themes:
        # Déterminer la taille du groupe
        target_size = min(theme.taille_defaut, theme.taille_max)
        
        # Prendre les prochains utilisateurs
        group_users = users[user_index:user_index + target_size]
        for user in group_users:
            affectation = Affectation(
                user_id=user.id,
                theme_id=theme.id
            )
            db.add(affectation)
        
        user_index += target_size
        if user_index >= total_users:
            break

async def allocate_progressive(db: AsyncSession, user_id: int):
    """
    Attribution progressive : quand un nouvel utilisateur s'inscrit après le début
    """
    # Récupérer config
    config_result = await db.execute(select(Config).where(Config.id == 1))
    config = config_result.scalar_one_or_none()
    
    if not config or not config.attribution_verrouillee:
        return None
    
    # Récupérer les thèmes avec leur nombre actuel de participants
    themes_result = await db.execute(select(Theme))
    themes = themes_result.scalars().all()
    
    # Calculer le taux de remplissage de chaque thème
    theme_scores = []
    for theme in themes:
        count_result = await db.execute(
            select(func.count(Affectation.user_id)).where(Affectation.theme_id == theme.id)
        )
        current_count = count_result.scalar()
        
        # Calculer un score : priorité aux thèmes qui n'ont pas atteint leur taille_min
        if current_count < theme.taille_min:
            priority = 100  # Priorité maximale
        elif current_count >= theme.taille_max:
            priority = -1  # Ne plus attribuer
        else:
            priority = theme.taille_max - current_count  # Plus il manque, plus prioritaire
        
        theme_scores.append((theme.id, priority, current_count))
    
    # Filtrer les thèmes disponibles
    available_themes = [(t_id, priority) for t_id, priority, _ in theme_scores if priority >= 0]
    
    if not available_themes:
        return None
    
    # Choisir aléatoirement parmi les prioritaires
    available_themes.sort(key=lambda x: x[1], reverse=True)
    max_priority = available_themes[0][1]
    top_themes = [t_id for t_id, priority in available_themes if priority == max_priority]
    
    selected_theme_id = random.choice(top_themes)
    
    # Créer l'affectation
    affectation = Affectation(
        user_id=user_id,
        theme_id=selected_theme_id
    )
    db.add(affectation)
    await db.commit()
    
    return selected_theme_id