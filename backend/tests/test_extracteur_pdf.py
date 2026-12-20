"""Tests de l'extraction PDF textuelle et OCR."""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.services.extracteur_pdf import ExtracteurPDF


def _pdf_avec_pages(*textes):
    pages = []
    for numero, texte in enumerate(textes, start=1):
        page = MagicMock()
        page.page_number = numero
        page.image = object()
        page.extract_text.return_value = texte
        page.to_image.return_value = SimpleNamespace(original=page.image)
        pages.append(page)

    pdf = MagicMock()
    pdf.__enter__.return_value.pages = pages
    return pdf, pages


def test_extraire_pdf_textuel_sans_ocr():
    pdf, _ = _pdf_avec_pages("  CV textuel  ")

    with (
        patch("app.services.extracteur_pdf.pdfplumber.open", return_value=pdf),
        patch("app.services.extracteur_pdf.pytesseract.image_to_string") as ocr,
    ):
        texte = ExtracteurPDF().extraire_texte(b"%PDF")

    assert texte == "CV textuel"
    ocr.assert_not_called()


def test_extraire_pdf_scane_par_ocr():
    pdf, pages = _pdf_avec_pages(None)

    with (
        patch("app.services.extracteur_pdf.pdfplumber.open", return_value=pdf),
        patch(
            "app.services.extracteur_pdf.pytesseract.image_to_string",
            return_value="Texte du CV scanné",
        ) as ocr,
    ):
        texte = ExtracteurPDF().extraire_texte(b"%PDF")

    assert texte == "Texte du CV scanné"
    pages[0].to_image.assert_called_once_with(resolution=300)
    ocr.assert_called_once_with(pages[0].image, lang="fra+eng")


def test_extraire_pdf_mixte_ocr_uniquement_sur_pages_sans_texte():
    pdf, pages = _pdf_avec_pages(
        "Première page textuelle", "  ", "Dernière page textuelle"
    )

    with (
        patch("app.services.extracteur_pdf.pdfplumber.open", return_value=pdf),
        patch(
            "app.services.extracteur_pdf.pytesseract.image_to_string",
            return_value="Page scannée",
        ) as ocr,
    ):
        texte = ExtracteurPDF().extraire_texte(b"%PDF")

    assert texte == "Première page textuelle\nPage scannée\nDernière page textuelle"
    pages[0].to_image.assert_not_called()
    pages[1].to_image.assert_called_once_with(resolution=300)
    pages[2].to_image.assert_not_called()
    ocr.assert_called_once_with(pages[1].image, lang="fra+eng")


def test_echec_ocr_indique_la_page():
    pdf, _ = _pdf_avec_pages(None)

    with (
        patch("app.services.extracteur_pdf.pdfplumber.open", return_value=pdf),
        patch(
            "app.services.extracteur_pdf.pytesseract.image_to_string",
            side_effect=RuntimeError("moteur indisponible"),
        ),
        pytest.raises(ValueError, match="OCR de la page 1"),
    ):
        ExtracteurPDF().extraire_texte(b"%PDF")


def test_pdf_illisible_propage_une_erreur():
    with (
        patch(
            "app.services.extracteur_pdf.pdfplumber.open",
            side_effect=ValueError("PDF invalide"),
        ),
        pytest.raises(ValueError, match="PDF invalide"),
    ):
        ExtracteurPDF().extraire_texte(b"contenu invalide")
