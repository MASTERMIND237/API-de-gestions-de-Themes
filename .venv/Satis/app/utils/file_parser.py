import os
from typing import List, Dict
import PyPDF2
from docx import Document

async def parse_themes_from_file(file_path: str, file_ext: str) -> List[Dict[str, str]]:
    """Extraire la liste des thèmes depuis un fichier"""
    themes = []
    
    if file_ext == '.pdf':
        themes = await parse_pdf(file_path)
    elif file_ext == '.docx':
        themes = await parse_docx(file_path)
    
    # Nettoyer et formater
    cleaned_themes = []
    for theme in themes:
        theme = theme.strip()
        if theme and len(theme) > 2:
            cleaned_themes.append({"intitule": theme})
    
    return cleaned_themes

async def parse_pdf(file_path: str) -> List[str]:
    """Lire un PDF ligne par ligne (chaque ligne = un thème)"""
    themes = []
    with open(file_path, 'rb') as file:
        pdf_reader = PyPDF2.PdfReader(file)
        for page in pdf_reader.pages:
            text = page.extract_text()
            lines = text.split('\n')
            for line in lines:
                if line.strip() and not line.strip().isdigit():
                    themes.append(line.strip())
    return themes

async def parse_docx(file_path: str) -> List[str]:
    """Lire un DOCX ligne par ligne"""
    themes = []
    doc = Document(file_path)
    for paragraph in doc.paragraphs:
        text = paragraph.text.strip()
        if text:
            themes.append(text)
    return themes