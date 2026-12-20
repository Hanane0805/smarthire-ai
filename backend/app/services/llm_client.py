"""Client LLM léger via HTTP (Gemini, Groq, OpenAI) sans stockage local de modèle."""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

_DEFAULTS = {
    "gemini": {
        "model": "gemini-2.5-flash",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
    },
    "groq": {
        "model": "llama-3.3-70b-versatile",
        "base_url": "https://api.groq.com/openai/v1",
    },
    "openai": {
        "model": "gpt-4o-mini",
        "base_url": "https://api.openai.com/v1",
    },
}


def _secret(value: Any) -> str:
    if value is None:
        return ""
    if hasattr(value, "get_secret_value"):
        return value.get_secret_value().strip()
    return str(value).strip()


def _extraire_json(texte: str) -> Any:
    """Extrait un objet/tableau JSON même si le modèle l'entoure de balises Markdown."""
    brut = (texte or "").strip()
    if not brut:
        raise ValueError("Réponse LLM vide")

    bloc = re.search(r"```(?:json)?\s*([\s\S]*?)```", brut, re.IGNORECASE)
    if bloc:
        brut = bloc.group(1).strip()

    try:
        return json.loads(brut)
    except json.JSONDecodeError:
        debut_obj = brut.find("{")
        debut_arr = brut.find("[")
        candidats = [i for i in (debut_obj, debut_arr) if i != -1]
        if not candidats:
            raise
        debut = min(candidats)
        fin = max(brut.rfind("}"), brut.rfind("]"))
        if fin <= debut:
            raise
        return json.loads(brut[debut : fin + 1])


class LLMClient:
    """Appelle une API LLM externe (Gemini, Groq ou OpenAI) avec repli sûr."""

    @staticmethod
    def _resoudre_config() -> tuple[str | None, str, str, str]:
        provider_cfg = (getattr(settings, "llm_provider", "auto") or "auto").strip().lower()
        if provider_cfg == "none":
            return None, "", "", ""

        generic_key = _secret(getattr(settings, "llm_api_key", None))
        gemini_key = _secret(getattr(settings, "gemini_api_key", None))
        groq_key = _secret(getattr(settings, "groq_api_key", None))
        openai_key = _secret(getattr(settings, "openai_api_key", None))

        provider: str | None = None
        api_key = ""

        if provider_cfg == "auto":
            if gemini_key or generic_key.startswith("AIza"):
                provider = "gemini"
                api_key = gemini_key or generic_key
            elif groq_key or generic_key.startswith("gsk_"):
                provider = "groq"
                api_key = groq_key or generic_key
            elif openai_key or generic_key:
                provider = "openai"
                api_key = openai_key or generic_key
        elif provider_cfg in _DEFAULTS:
            key_map = {
                "gemini": gemini_key or generic_key,
                "groq": groq_key or generic_key,
                "openai": openai_key or generic_key,
            }
            api_key = key_map[provider_cfg]
            if api_key:
                provider = provider_cfg

        if not provider or not api_key:
            return None, "", "", ""

        defaults = _DEFAULTS[provider]
        model = (getattr(settings, "llm_model", "") or "").strip() or defaults["model"]
        base_url = (getattr(settings, "llm_base_url", "") or "").strip().rstrip("/") or defaults["base_url"]
        return provider, api_key, model, base_url

    @classmethod
    def est_configure(cls) -> bool:
        provider, api_key, _, _ = cls._resoudre_config()
        return bool(provider and api_key)

    @classmethod
    def statut(cls) -> Dict[str, Any]:
        provider, _, model, _ = cls._resoudre_config()
        return {
            "actif": bool(provider),
            "provider": provider,
            "model": model or None,
        }

    def _appeler_json(self, system_prompt: str, user_prompt: str) -> Any | None:
        provider, api_key, model, base_url = self._resoudre_config()
        if not provider or not api_key:
            return None

        timeout = float(getattr(settings, "llm_timeout_seconds", 20.0) or 20.0)
        try:
            if provider == "gemini":
                url = f"{base_url}/models/{model}:generateContent"
                resp = httpx.post(
                    url,
                    params={"key": api_key},
                    json={
                        "system_instruction": {"parts": [{"text": system_prompt}]},
                        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                        "generationConfig": {
                            "temperature": 0.4,
                            "responseMimeType": "application/json",
                        },
                    },
                    timeout=timeout,
                )
                resp.raise_for_status()
                data = resp.json()
                texte = data["candidates"][0]["content"]["parts"][0]["text"]
                return _extraire_json(texte)

            # Format compatible OpenAI (Groq / OpenAI)
            url = f"{base_url}/chat/completions"
            resp = httpx.post(
                url,
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "temperature": 0.4,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
                timeout=timeout,
            )
            resp.raise_for_status()
            data = resp.json()
            texte = data["choices"][0]["message"]["content"]
            return _extraire_json(texte)
        except Exception as exc:
            logger.warning("Appel LLM (%s) échoué, repli local activé : %s", provider, exc)
            return None

    def generer_quiz(
        self,
        *,
        cv_texte: str,
        offre_titre: str,
        offre_texte: str,
        cibles: List[Dict[str, Any]],
        nb_questions: int,
        difficulte: str,
    ) -> List[Dict[str, Any]] | None:
        """Génère des QCM contextualisés en JSON via le LLM configuré."""
        cibles_txt = "\n".join(
            f"- {c['nom']} (statut_cv={c['statut_cv']}, obligatoire={c['obligatoire']})"
            for c in cibles[:12]
        )
        system_prompt = (
            "Tu es un évaluateur technique senior francophone. "
            "Tu génères des QCM rigoureux basés sur un CV et une offre d'emploi. "
            "Réponds uniquement en JSON valide."
        )
        user_prompt = (
            f"Génère exactement {nb_questions} questions QCM en français au niveau '{difficulte}'.\n"
            f"Poste ciblé : {offre_titre}\n"
            f"Compétences ciblées :\n{cibles_txt or '- Compétences générales du poste'}\n\n"
            f"Extrait CV :\n{cv_texte[:2200]}\n\n"
            f"Extrait Offre :\n{offre_texte[:2200]}\n\n"
            "Format JSON attendu :\n"
            '{"questions": [{"competence_nom": "...", "statut_cv": "manquante|partielle|acquise|offre", '
            '"categorie": "technique|transversale|mise_en_situation", '
            '"difficulte": "debutant|intermediaire|avance", '
            '"enonce": "...", "options": ["A", "B", "C", "D"], '
            '"bonne_reponse_index": 0, "explication": "..."}]}'
        )
        payload = self._appeler_json(system_prompt, user_prompt)
        if not isinstance(payload, dict):
            return None
        items = payload.get("questions")
        if not isinstance(items, list):
            return None

        valides: List[Dict[str, Any]] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            enonce = str(item.get("enonce") or "").strip()
            options = item.get("options")
            idx = item.get("bonne_reponse_index")
            explication = str(item.get("explication") or "").strip()
            if (
                not enonce
                or not isinstance(options, list)
                or len(options) != 4
                or not all(isinstance(o, str) and o.strip() for o in options)
                or not isinstance(idx, int)
                or not (0 <= idx <= 3)
                or not explication
            ):
                continue
            statut_cv = str(item.get("statut_cv") or "offre").strip()
            if statut_cv not in ("manquante", "partielle", "acquise", "offre"):
                statut_cv = "offre"
            diff = str(item.get("difficulte") or "intermediaire").strip()
            if diff not in ("debutant", "intermediaire", "avance"):
                diff = "intermediaire"
            cat = str(item.get("categorie") or "technique").strip()[:40] or "technique"
            valides.append(
                {
                    "competence_nom": str(item.get("competence_nom") or "Compétence")[:200],
                    "statut_cv": statut_cv,
                    "categorie": cat,
                    "difficulte": diff,
                    "enonce": enonce,
                    "options": [o.strip() for o in options],
                    "bonne_reponse_index": idx,
                    "explication": explication,
                }
            )
        return valides[:nb_questions] if valides else None

    def generer_plan_interview(
        self,
        *,
        cv_texte: str,
        offre_titre: str,
        offre_entreprise: str | None,
        offre_texte: str,
        acquises: List[str],
        manquantes: List[str],
        type_entretien: str,
        nb_questions: int,
    ) -> List[Dict[str, Any]] | None:
        """Génère un plan de questions d'entretien sur mesure en JSON."""
        system_prompt = (
            "Tu es un recruteur expert francophone. Tu prépares un guide d'entretien "
            "réaliste ancré sur le CV du candidat et l'offre d'emploi. Réponds uniquement en JSON."
        )
        user_prompt = (
            f"Génère exactement {nb_questions} questions d'entretien de type '{type_entretien}'.\n"
            f"Poste : {offre_titre} ({offre_entreprise or 'Entreprise non précisée'})\n"
            f"Compétences acquises CV∩Offre : {', '.join(acquises[:8]) or 'Aucune'}\n"
            f"Compétences manquantes/écarts : {', '.join(manquantes[:8]) or 'Aucune'}\n\n"
            f"Extrait CV :\n{cv_texte[:2200]}\n\n"
            f"Extrait Offre :\n{offre_texte[:2200]}\n\n"
            "Format JSON attendu :\n"
            '{"questions": [{"theme": "presentation|competence_acquise|ecart_competence|comportemental|projection", '
            '"competence": "...", "question": "...", '
            '"criteres_attendus": ["mot1", "mot2"], "piste_reponse": "..."}]}'
        )
        payload = self._appeler_json(system_prompt, user_prompt)
        if not isinstance(payload, dict):
            return None
        items = payload.get("questions")
        if not isinstance(items, list):
            return None

        valides: List[Dict[str, Any]] = []
        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            question_txt = str(item.get("question") or "").strip()
            if not question_txt:
                continue
            criteres = item.get("criteres_attendus")
            if not isinstance(criteres, list):
                criteres = []
            criteres_clean = [str(c).strip().lower() for c in criteres if str(c).strip()][:8]
            valides.append(
                {
                    "index": idx,
                    "theme": str(item.get("theme") or "technique")[:40],
                    "competence": str(item.get("competence") or "Poste")[:120],
                    "question": question_txt,
                    "criteres_attendus": criteres_clean or ["exemple", "résultat"],
                    "piste_reponse": str(
                        item.get("piste_reponse")
                        or "Appuyez votre réponse sur la méthode STAR (Situation, Tâche, Action, Résultat)."
                    ).strip(),
                }
            )
        return valides[:nb_questions] if len(valides) >= min(3, nb_questions) else None

    def evaluer_reponse_interview(
        self,
        *,
        question_item: Dict[str, Any],
        reponse_candidat: str,
        offre_titre: str,
    ) -> tuple[float, str] | None:
        """Évalue la réponse du candidat via LLM et retourne (note_sur_10, feedback_markdown)."""
        system_prompt = (
            "Tu es un recruteur bienveillant et rigoureux. Tu évalues une réponse d'entretien "
            "selon la méthode STAR, la précision technique et la pertinence pour le poste. "
            "Réponds uniquement en JSON."
        )
        user_prompt = (
            f"Poste : {offre_titre}\n"
            f"Thème : {question_item.get('competence', 'Général')}\n"
            f"Question posée : {question_item.get('question', '')}\n"
            f"Critères attendus : {', '.join(question_item.get('criteres_attendus', []))}\n"
            f"Réponse du candidat :\n{reponse_candidat[:2500]}\n\n"
            "Format JSON attendu :\n"
            '{"note": 7.5, "points_forts": ["..."], "ameliorations": ["..."], "conseil": "..."}'
        )
        payload = self._appeler_json(system_prompt, user_prompt)
        if not isinstance(payload, dict):
            return None

        try:
            note_raw = float(payload.get("note"))
        except (TypeError, ValueError):
            return None
        note = round(min(10.0, max(1.0, note_raw)), 1)

        points_forts = [
            str(x).strip()
            for x in (payload.get("points_forts") or [])
            if str(x).strip()
        ]
        ameliorations = [
            str(x).strip()
            for x in (payload.get("ameliorations") or [])
            if str(x).strip()
        ]
        conseil = str(payload.get("conseil") or "").strip()

        lignes = [
            f"**Évaluation IA ({note}/10)** — Thème : *{question_item.get('competence', 'Général')}*"
        ]
        if points_forts:
            lignes.append(f"- **Points forts** : {', '.join(points_forts[:3])}.")
        if ameliorations:
            lignes.append(f"- **À améliorer** : {', '.join(ameliorations[:3])}.")
        if conseil:
            lignes.append(f"- **Conseil recruteur** : {conseil}")
        return note, "\n".join(lignes)

    def generer_recommandations_enrichies(
        self,
        *,
        cv_texte: str,
        offre_titre: str,
        score: float,
        gaps: List[str],
    ) -> List[Dict[str, str]] | None:
        """Génère 2 à 3 recommandations personnalisées basées sur le contenu réel CV × Offre."""
        system_prompt = (
            "Tu es un coach carrière / recruteur technique. "
            "Propose des recommandations concrètes, actionnables et éthiques (aide humaine) en JSON."
        )
        user_prompt = (
            f"Poste visé : {offre_titre} (score actuel : {score:.1f}%)\n"
            f"Écarts principaux : {', '.join(gaps[:8]) or 'Aucun écart majeur'}\n"
            f"Extrait CV :\n{cv_texte[:1800]}\n\n"
            "Format JSON attendu :\n"
            '{"recommandations": [{"type": "amelioration_cv|competence_a_developper", '
            '"priorite": "haute|moyenne|basse", "texte": "..."}]}'
        )
        payload = self._appeler_json(system_prompt, user_prompt)
        if not isinstance(payload, dict):
            return None
        items = payload.get("recommandations")
        if not isinstance(items, list):
            return None

        valides: List[Dict[str, str]] = []
        for item in items[:3]:
            if not isinstance(item, dict):
                continue
            texte = str(item.get("texte") or "").strip()
            if not texte:
                continue
            rtype = str(item.get("type") or "amelioration_cv")
            if rtype not in ("amelioration_cv", "competence_a_developper"):
                rtype = "amelioration_cv"
            prio = str(item.get("priorite") or "moyenne")
            if prio not in ("haute", "moyenne", "basse"):
                prio = "moyenne"
            valides.append({"type": rtype, "priorite": prio, "texte": texte})
        return valides or None
