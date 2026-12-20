# Workflows n8n — SmartHire AI

Ce dossier contient les workflows n8n exportés au format JSON.
Importez-les dans n8n via l'interface web (http://localhost:5678).

## Workflows

| Workflow | Fichier | Déclencheur | Description |
| --- | --- | --- | --- |
| W1 | `W1_notification_apres_analyse.json` | Webhook | Envoie un récapitulatif par email au candidat après une analyse |
| W2 | `W2_resume_hebdomadaire.json` | Cron (hebdo) | Rapport hebdomadaire à l'administrateur |
| W3 | `W3_alerte_echec.json` | Cron | Alerte sur le taux d'échec d'extraction |

## Configuration

1. Importer le workflow dans n8n
2. Configurer les credentials SMTP (Email / SMTP)
3. Définir le webhook URL du workflow W1 dans `.env` :
   ```
   N8N_WEBHOOK_URL=http://n8n:5678/webhook
   ```
4. Activer le workflow
