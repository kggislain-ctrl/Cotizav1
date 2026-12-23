# Coutiza 1.0 (MVP)

Les registres d'une tontine sur un seul téléphone, utilisés par le bureau (présidente, trésorière,
secrétaire) ; les membres reçoivent les informations dans leur groupe WhatsApp. Fonctionne sans connexion.

## Ce que Coutiza remplace

| Cahier | Dans l'application |
|---|---|
| Liste des membres, bureau | Les membres (mains, téléphone), Organisation > Le bureau |
| Cotisations | Réunion : payé, partiel, pas payé ; solidarité facultative |
| Présences | Faire l'appel, amende automatique des absents |
| Ordre de passage | Tirage au sort, ajustement, cycles |
| Caisse (entrées, sorties) | Argent > La caisse |
| Amendes, prêts | Argent > Amendes, Prêts (intérêts, échéance, remboursements) |
| Aides, événements | Argent > Aides et événements |
| Dettes | Argent > Qui doit quoi |
| Procès-verbaux, annonces | Messages et rapports |

Français et anglais. Aucun paiement ne passe par l'application : elle tient les comptes.

## Obtenir l'APK
Actions > « Construire l'APK Android » > Run workflow. Le fichier est dans l'artifact `coutiza-apk`.
La clé de signature est créée à la première compilation dans `signature/` : **ne la supprimez pas**
(sans elle, une mise à jour obligerait à désinstaller, donc à perdre les données). Gardez le dépôt privé.
Pour le Play Store, il faudra une clé secrète distincte.

## Tester avec une vraie tontine (scénario conseillé)
1. Créer la tontine avec la solidarité si elle existe, puis Organisation > Règles (montants des amendes).
2. Ajouter les membres, nommer le bureau, tirer ou ajuster l'ordre de passage.
3. Tenir une réunion : paiements, appel, « Envoyer le point », « Terminer la réunion ».
4. Noter une dépense, une amende, un prêt, une aide, puis envoyer le bilan de la caisse.
5. Réglages > Copier la sauvegarde, et la coller dans WhatsApp.

## Limites actuelles
- Un seul téléphone : pas encore de comptes, d'invitations ni de synchronisation (il faut un serveur).
- WhatsApp : l'application prépare le message, la personne choisit le groupe et appuie sur envoyer.
- Une réunion terminée ne se modifie plus ; un paiement en retard se note dans « Qui doit quoi ».
- Le bénéficiaire cotise comme les autres.
- Les données restent sur le téléphone : sauvegardez après chaque réunion.

## Code
```
main.py
coutiza/            config, base SQLite (migrations), textes FR/EN, journal, protections
coutiza/services/   logique métier sans interface : tontines, caisse, bureau, rapports, sauvegarde
coutiza/ui/         thème, composants, navigation, un fichier par écran
tests/              python -m unittest discover -s tests -v
```
Sur ordinateur : `pip install -r requirements.txt` puis `python main.py`. Flet est figé en 0.28.3.
