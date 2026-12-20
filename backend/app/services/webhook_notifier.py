"""WebhookNotifier — déclenche les workflows n8n après une analyse."""

import httpx
import logging
from app.config import settings

logger = logging.getLogger(__name__)


class WebhookNotifier:
    """Appelle le webhook n8n W1 (notification après analyse)."""

    def notifier_analyse(self, analyse_id: int) -> bool:
        url = f"{settings.n8n_webhook_url}/analyse-terminee"
        try:
            response = httpx.post(
                url,
                json={"analyse_id": analyse_id, "source": "smarthire-ai"},
                timeout=10.0,
            )
            response.raise_for_status()
            logger.info(f"Notification n8n envoyée pour analyse #{analyse_id}")
            return True
        except Exception as e:
            # Échec non bloquant : l'analyse est conservée
            logger.warning(f"Webhook n8n échoué pour analyse #{analyse_id} : {e}")
            return False
