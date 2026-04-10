from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List
from app.database import get_db
from app.models import Theme, Affectation, Config
from app.schemas import ThemeCreate, ThemeResponse
from app.auth import require_gestionnaire
from app.utils.file_parser import parse_themes_from_file
import os
import shutil

router = APIRouter()

@router.post("/upload-file", dependencies=[Depends(require_gestionnaire)])
async def upload_themes_file(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db)
):
    """Uploader un fichier (DOCX/PDF) pour extraire les thèmes"""
    # Vérifier l'extension
    allowed_extensions = ['.docx', '.pdf']
    file_ext = os.path.splitext(file.filename)[1].lower()
    
    if file_ext not in allowed_extensions:
        raise HTTPException(status_code=400, detail="Format non supporté. Utilisez DOCX ou PDF")
    
    # Sauvegarder temporairement
    temp_path = f"uploads/{file.filename}"
    os.makedirs("uploads", exist_ok=True)
    
    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    try:
        # Extraire les thèmes
        themes_list = await parse_themes_from_file(temp_path, file_ext)
        
        # Supprimer les anciens thèmes
        await db.execute(select(Theme).delete())
        
        # Ajouter les nouveaux thèmes
        for theme_data in themes_list:
            theme = Theme(
                intitule=theme_data["intitule"],
                taille_min=2,  # Valeurs par défaut
                taille_max=5,
                taille_defaut=3
            )
            db.add(theme)
        
        await db.commit()
        
        return {"message": f"{len(themes_list)} thèmes importés", "count": len(themes_list)}
    
    finally:
        # Nettoyer
        if os.path.exists(temp_path):
            os.remove(temp_path)

@router.post("/manual", dependencies=[Depends(require_gestionnaire)])
async def add_themes_manual(
    themes: List[ThemeCreate],
    db: AsyncSession = Depends(get_db)
):
    """Ajouter des thèmes manuellement"""
    # Supprimer les anciens thèmes
    await db.execute(select(Theme).delete())
    
    # Ajouter les nouveaux
    for theme_data in themes:
        theme = Theme(**theme_data.dict())
        db.add(theme)
    
    await db.commit()
    
    return {"message": f"{len(themes)} thèmes ajoutés", "count": len(themes)}

@router.get("/", response_model=List[ThemeResponse])
async def get_themes(
    db: AsyncSession = Depends(get_db)
):
    """Récupérer tous les thèmes avec leur nombre de participants actuels"""
    # Récupérer les thèmes
    result = await db.execute(select(Theme))
    themes = result.scalars().all()
    
    # Compter les participants pour chaque thème
    themes_response = []
    for theme in themes:
        count_result = await db.execute(
            select(func.count(Affectation.user_id)).where(Affectation.theme_id == theme.id)
        )
        participants_count = count_result.scalar()
        
        themes_response.append(ThemeResponse(
            id=theme.id,
            intitule=theme.intitule,
            taille_min=theme.taille_min,
            taille_max=theme.taille_max,
            taille_defaut=theme.taille_defaut,
            participants_actuels=participants_count
        ))
    
    return themes_response

@router.put("/{theme_id}", dependencies=[Depends(require_gestionnaire)])
async def update_theme(
    theme_id: int,
    theme_data: ThemeCreate,
    db: AsyncSession = Depends(get_db)
):
    """Modifier un thème (tailles, intitulé)"""
    result = await db.execute(select(Theme).where(Theme.id == theme_id))
    theme = result.scalar_one_or_none()
    
    if not theme:
        raise HTTPException(status_code=404, detail="Thème non trouvé")
    
    theme.intitule = theme_data.intitule
    theme.taille_min = theme_data.taille_min
    theme.taille_max = theme_data.taille_max
    theme.taille_defaut = theme_data.taille_defaut
    
    await db.commit()
    
    return {"message": "Thème mis à jour"}