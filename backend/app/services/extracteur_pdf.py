"""ExtracteurPDF — lit un PDF et retourne le texte brut."""

import io
import re
import logging
import os

import pdfplumber
import pytesseract
from pdfplumber.page import Page

logger = logging.getLogger(__name__)

if os.name == "nt":
    pytesseract.pytesseract.tesseract_cmd = (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    )


class ExtracteurPDF:
    """Lit un PDF binaire et retourne un texte nettoyé."""

    def extraire_texte(self, contenu_pdf: bytes) -> str:
        try:
            with pdfplumber.open(io.BytesIO(contenu_pdf)) as pdf:
                pages_texte = []
                for page in pdf.pages:
                    texte = page.extract_text() or ""
                    if not self._nettoyer(texte):
                        texte = self._extraire_texte_ocr(page)
                    pages_texte.append(texte)
                texte_complet = self._nettoyer("\n".join(pages_texte))
                if not texte_complet:
                    raise ValueError(
                        "PDF vide, illisible ou sans texte extractible après OCR"
                    )
                return texte_complet
        except Exception as e:
            logger.error(f"Erreur extraction PDF : {e}")
            raise

    def _extraire_texte_ocr(self, page: Page) -> str:
        """Effectue l'OCR d'une page PDF sans couche texte exploitable."""
        try:
            image = page.to_image(resolution=300).original
            return pytesseract.image_to_string(image, lang="fra+eng")
        except Exception as e:
            raise ValueError(
                f"Échec de l'OCR de la page {page.page_number} : {e}"
            ) from e

    def _nettoyer(self, texte: str) -> str:
        """Supprime en-têtes/pieds de page, caractères parasites, normalise les espaces."""
        # Suppression des caractères non imprimables
        texte = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", texte)
        # Lignes vides multiples -> une seule
        texte = re.sub(r"\n{3,}", "\n\n", texte)
        # Espaces multiples
        texte = re.sub(r"[ \t]+", " ", texte)
        return texte.strip()
