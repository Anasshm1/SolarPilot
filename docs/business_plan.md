# SolarPilot : business plan

Version du 30/11/2026. Microprojet IA2, ENISo. Porteur du projet : [Nom].
Montants en dinars tunisiens (DT), hors taxes (HT).

> **Méthode.** Les besoins des installateurs décrits ici sont des hypothèses de marché, construites par profil d'installateur (sections 1.2 et 3.2). Aucune n'est encore mesurée : elles seront vérifiées pendant le pilote (section 13). Les règles PROSOL et les chiffres du marché viennent de sources publiques datées (section 14). Les chiffres financiers sont des hypothèses, sauf le coût de l'IA, qui est mesuré.

## Résumé

| | |
|---|---|
| Problème | Un installateur solaire suit de nombreux dossiers PROSOL en même temps (hypothèse). Une pièce manquante ou une étape oubliée retarde son paiement, car la banque ne lui verse le crédit qu'après la mise en service par la STEG (vérifié). |
| Solution | SolarPilot, le CRM des installateurs solaires. Tous les dossiers sur un écran, avec l'étape, ce qui manque et qui doit agir. Un espace client qui informe le client sans qu'il appelle. Un devis PDF depuis une photo de facture STEG. |
| Cible | Installateurs agréés par l'ANME, avec des commerciaux et 20 à 40 dossiers en cours : le profil « peut-être » (hypothèse). |
| Offre | Pilote gratuit de 30 jours. L'import du fichier Excel est fait pour l'installateur. Le premier mois payant est remboursé sur simple demande. |
| Prix | 79 DT HT par mois et par entreprise (hypothèse : le haut de la fourchette de 50 à 80 DT du profil cible). |
| Seuil de rentabilité | 8 clients payants sans salaire. 28 avec un salaire de 1 500 DT par mois. |
| Année 1 (déc. 2026 à nov. 2027) | Cas de base : 21 clients à la fin, 9 036 DT de chiffre d'affaires, 607 DT de résultat, sans salaire. |
| Besoin de financement | 3 500 DT (cas de base), 4 500 DT pour couvrir un risque à la fois. |
| État | Produit construit et testé (193 tests automatiques). Démonstration le 01/12/2026. Aucun client payant. |
| Prochaine étape | 3 installateurs pilotes en janvier 2027, dont au moins 2 du profil « peut-être ». |

## 1. Le problème

### 1.1 Ce que disent les textes (vérifié)

Manuel des procédures PROSOL Elec Économique de la STEG, version du 01/10/2025 :

| Règle | Conséquence pour l'installateur |
|---|---|
| Installation dans les 30 jours ouvrables. Mise en service par la STEG dans les 30 jours ouvrables après la demande de l'installateur | Un dossier reste ouvert longtemps : jusqu'à 60 jours ouvrables pour ces deux étapes seulement |
| La banque verse le crédit à l'installateur après la mise en service par la STEG | Chaque dossier bloqué retarde l'argent de l'installateur |
| Frais de gestion et de réception technique : 107,100 DT TTC, à la charge de l'installateur | L'installateur avance des frais sur chaque dossier |
| Conditions du client : plus de 1 200 et jusqu'à 1 800 kWh par an, compteur à son nom, aucune facture STEG impayée, une seule fois par abonné | Chaque dossier demande des pièces à vérifier : facture, CIN, signatures |
| L'installateur doit être agréé par l'ANME | Les clients possibles sont des entreprises identifiables |

Signal public : WebManagerCenter, 29/07/2026, « Photovoltaïque : la Chambre nationale réclame un cadre fiscal plus favorable et des procédures simplifiées ». La chambre y appelle à « accélérer les procédures administratives en réduisant les délais de traitement des dossiers ».

### 1.2 Ce que nous supposons (hypothèses de marché)

| Hypothèse | Profil concerné |
|---|---|
| Le suivi des dossiers prend plus de temps que le devis | « Peut-être » (8 à 20 personnes, avec commerciaux) |
| Les pièces manquantes (CIN, document non signé) et l'attente de la STEG bloquent les dossiers | Tous |
| Le gérant appelle chaque commercial chaque semaine pour savoir où en est chaque dossier | « Peut-être » |
| L'Excel partagé n'est pas mis à jour, chaque chantier a son groupe WhatsApp, les dossiers sont sur papier | « Peut-être » |
| PROSOL Économique apporte plus de petits dossiers à faible marge, donc plus de travail administratif par dinar gagné | « Peut-être » |
| Un outil trop compliqué est abandonné : Odoo a été essayé puis laissé après un mois | « Peut-être » |
| Les clients appellent souvent pour connaître l'avancement, surtout pendant l'attente STEG | Tous |
| Les clients demandent l'option batterie, à cause des coupures | « Oui, mais… » |
| Pour les petits installateurs, les vrais soucis sont ailleurs : prix du matériel (douane, taxes), concurrence sur les prix | « Non » (3 à 6 personnes) |

Signal public sur la dernière ligne : Business News, 09/10/2026, « Énergies renouvelables : le secteur réclame la suppression des droits de douane sur les batteries et les panneaux solaires ».

Détail par profil : section 3.2.

## 2. La solution et l'état du produit

Principe : le site attire, le CRM décide, l'espace client rassure.

| Partie | Pour qui | Ce qu'elle fait | État au 30/11/2026 |
|---|---|---|---|
| CRM | Le gérant et les commerciaux, un compte par personne (rôle Responsable ou Commercial) | Clients triés chaud, tiède, froid. Page « Aujourd'hui » avec les actions du jour. Fiche client : étape, prochaine action, historique, documents, messages. Tableau de bord des dossiers bloqués | Construit, testé |
| Étapes du dossier | L'installateur et son client | Contact, Devis envoyé, Signé, Dossier complet, Déposé à la STEG, Installé, Payé (ou Perdu). Un message WhatsApp prêt à chaque étape | Construit, testé |
| Devis depuis une facture | Les commerciaux | Photo de la facture STEG, lecture par IA, dimensionnement, économies, retour sur investissement, devis PDF et lien WhatsApp. Alerte si la facture est estimée | Construit, testé |
| Espace client | Le client de l'installateur (lien privé et code à 4 chiffres) | Avancement et qui doit agir, pièces manquantes, envoi des documents, contrôle des pièces par IA (l'installateur valide), questions, recommandation d'un voisin | Construit, testé |
| Assistant de l'espace client | Le client | Répond en français ou en darija, par des règles et une FAQ, sans IA. Les questions de prix, de négociation et les réclamations vont à l'installateur | Construit, testé |
| Dossier en ZIP | L'installateur | Documents validés, devis et résumé dans un seul fichier | Construit |
| Site de l'installateur | Les visiteurs | Présentation, photos de chantiers, étapes PROSOL, formulaire de contact qui crée un contact dans le CRM. Ni prix ni simulateur | Construit. Hébergement HTTPS à faire |

| Preuve | Valeur |
|---|---|
| Tests automatiques | 193, tous passent |
| Lecture de facture par IA (Gemini 3.5 Flash-Lite) | 97 % des champs corrects, consommation (kWh) correcte sur 3 factures sur 3. Échantillon très petit : 6 lectures, 24/11/2026 |
| Coût de l'IA par facture | 0,0009 $ (moins de 0,01 DT), mesuré sur les mêmes 6 lectures |
| Sécurité | Audit du 30/11/2026. Deux réglages faits : erreurs masquées aux utilisateurs, taille des requêtes limitée. Avant le premier vrai client : HTTPS, photos du site sans position GPS, disque chiffré et sauvegardes, bibliothèques à jour, limites d'essais de mots de passe et de codes, mots de passe plus forts, lien client révocable, script externe vérifié |

Ce qu'un outil généraliste ne fait pas : lire une facture STEG, connaître les étapes et les pièces PROSOL (règles datées et sourcées dans `data/prosol.json`), répondre en darija, travailler avec WhatsApp, donner un espace au client.

## 3. Le marché

### 3.1 Chiffres publics

| Indicateur | Valeur | Date | Périmètre | Source |
|---|---|---|---|---|
| Puissance installée sur les toits via PROSOL Elec | près de 450 MW | 22/04/2026 | toits des habitations | WebManagerCenter (avec TAP) |
| Puissance raccordée au réseau basse tension | plus de 420 MW | en 2025 (article du 09/09/2026) | toute la basse tension, pas seulement PROSOL | Webdo, selon l'ANME |
| Systèmes installés chez les particuliers | plus de 150 000 | article du 09/09/2026, année non précisée | tous les particuliers | Webdo |
| Potentiel de PROSOL Elec Économique | environ 65 000 ménages | 31/07/2026 | ménages de 1 200 à 1 800 kWh par an | L'Économiste Maghrébin, selon la STEG |
| Financement | consultation pour mobiliser près d'un milliard de dinars sur 2026-2028 | 22/04/2026 | article sur PROSOL Elec | WebManagerCenter (avec TAP) |
| Installateurs agréés par l'ANME | aucun chiffre récent trouvé | | | à demander à l'ANME |

Les deux chiffres de puissance n'ont ni la même date ni le même périmètre. Ils donnent un ordre de grandeur : 400 à 450 MW sur les toits. Le marché des installations existe et il est financé. Il manque le nombre d'installateurs, donc la taille de notre marché en entreprises.

### 3.2 La cible (hypothèse)

| Segment | Part (estimation) | Prix accepté (hypothèse) | Rôle dans le plan |
|---|---|---|---|
| Le « peut-être » : 8 à 20 personnes, des commerciaux, 20 à 40 dossiers en cours. A essayé Odoo et l'a abandonné : trop compliqué | environ 35 % | 50 à 80 DT par mois | Cible principale |
| Le « oui, mais… » : jeune gérant, environ 6 personnes, veut grandir. Veut un devis propre et l'option batterie | environ 15 % | 30 à 60 DT par mois | Pilotes et témoignages : mois gratuit contre un témoignage, puis 59 DT ou paiement au dossier |
| Le « non » : 3 à 6 personnes, le gérant vend lui-même. Ses soucis : prix du matériel, concurrence | environ 50 % | 0 DT par mois | Pas la cible au lancement. Offre au dossier signé (section 6) |

Les parts viennent d'un résumé de scénarios du 26/11/2026. Ce ne sont pas des mesures : nous ne les multiplions pas par un nombre d'installateurs.

### 3.3 Ce qu'il nous faut

Le plan part du nombre de clients nécessaires, pas d'une taille de marché que nous ne pouvons pas mesurer.

| Objectif | Clients payants |
|---|---|
| Couvrir les coûts, sans salaire | 8 |
| Payer un salaire de 1 500 DT par mois | 28 |
| Plafond avec 3 nouveaux clients par mois et 5 % de perte par mois | 60 |

La liste des installateurs agréés, à demander à l'ANME en décembre 2026, dira si 28 clients sont un objectif réaliste.

## 4. La concurrence

| Type | Exemples | Ce qu'ils font | Limite pour un installateur PROSOL |
|---|---|---|---|
| Outils actuels | Excel, Google Sheets ou Drive, groupes WhatsApp, papier, Word ou Canva pour les devis | Gratuits et connus de tous | Rien ne signale une pièce manquante ou un dossier bloqué. L'Excel partagé n'est pas à jour. Le client doit appeler |
| CRM et ERP généralistes | Odoo, Bitrix24, ClickUp, monday.com | Suivi commercial, tâches. Odoo peut être configuré pour le solaire par un intégrateur | À paramétrer. Jugé trop compliqué par le profil cible, qui a abandonné Odoo après un mois (hypothèse). Ne lisent pas une facture STEG et ne connaissent pas les étapes PROSOL |
| CRM solaires étrangers | iColl, Reonic | iColl : CRM français avec devis, CERFA, déclaration préalable et suivi des aides françaises. Reonic : CRM, conception 3D du toit, devis | Faits pour les démarches d'autres pays. PROSOL et la STEG n'apparaissent pas dans les descriptions trouvées |
| Conception et simulation | OpenSolar, PVsyst | Dimensionnement, simulation de production | Ne connaissent pas le dossier PROSOL |
| Outils tunisiens spécialisés | Aucun trouvé (une recherche web, le 30/11/2026) | | |

Prix des concurrents : non trouvés.

Positionnement : le suivi du dossier PROSOL, de la facture STEG au paiement de l'installateur, avec le client informé, dans un outil assez simple pour être gardé. Aucun des outils trouvés ne le fait.

## 5. L'offre (méthode Hormozi)

Hormozi mesure la valeur d'une offre ainsi : (résultat recherché × probabilité perçue de l'obtenir) ÷ (délai × effort). L'offre augmente le haut de la fraction et réduit le bas.

### 5.1 Le résultat recherché (hypothèse)

Voir où en est chaque dossier sur un seul écran. Ne perdre aucun dossier. Être payé plus vite. Recevoir moins d'appels.

### 5.2 Problèmes et solutions

| Étape de l'installateur | Problème | Solution | Livrée par |
|---|---|---|---|
| Trouver des clients | Peu de contacts, les hésitants sont oubliés (hypothèse) | Formulaire du site qui crée un contact trié dans le CRM. Recommandation d'un voisin depuis l'espace client. Relance WhatsApp prête | Produit |
| Faire le devis | Erreurs de dimensionnement des nouveaux commerciaux, devis peu professionnels (hypothèse) | Devis PDF depuis une photo de facture, sur téléphone, devant le client | Produit |
| Proposer une batterie | Les clients en demandent à cause des coupures (hypothèse). La STEG autorise les batteries depuis juillet 2026 (presse, à confirmer) | Option batterie dans le devis | À construire (mars 2027) |
| Monter le dossier | Pièces manquantes (hypothèse). Conditions à vérifier sur pièces (vérifié) | Pièces manquantes affichées dans l'espace client, envoi par le client, contrôle par IA validé par l'installateur, dossier en ZIP | Produit |
| Attendre la STEG et la banque | Jusqu'à 60 jours ouvrables pour l'installation et la mise en service, paiement après la mise en service (vérifié) | Étape, prochaine action et date pour chaque dossier. Page « Aujourd'hui ». Tableau de bord des dossiers bloqués | Produit |
| Répondre aux clients | Appels sur l'avancement (hypothèse) | Espace client : avancement, qui doit agir, assistant en français ou en darija | Produit |
| Piloter l'équipe | Le gérant appelle tout le monde chaque semaine. L'Excel partagé n'est pas à jour (hypothèse) | Un compte par personne, tous les dossiers sur un écran | Produit |
| Démarrer avec l'outil | Pas le temps de saisir les clients existants. Un outil trop compliqué est abandonné, comme Odoo (hypothèse) | Import du fichier Excel, fait à la main par nous. Mise en route d'une heure avec l'équipe. Écrans faits pour le téléphone | Service (nous) et produit |

### 5.3 Effet sur l'équation de valeur

| Levier | Ce que fait l'offre |
|---|---|
| Résultat recherché (augmenter) | Tous les dossiers sur un écran. Le client est informé sans appeler |
| Probabilité perçue (augmenter) | Démonstration sur une facture de l'installateur. Témoignages des pilotes. Remboursement sur demande |
| Délai (réduire) | Les dossiers sont visibles dès le premier jour, car l'import est fait pour l'installateur |
| Effort (réduire) | Rien à saisir au départ. Écrans faits pour le téléphone. Messages WhatsApp prêts |

### 5.4 L'offre complète

Nom : « Pilote gratuit de 30 jours pour installateurs PROSOL : zéro dossier oublié ».

| Formule MAGIC | Dans le nom |
|---|---|
| Raison d'agir | gratuit |
| À qui | installateurs PROSOL |
| Objectif | zéro dossier oublié |
| Durée | 30 jours |
| Format | pilote |

| Élément | Détail |
|---|---|
| Cœur | CRM, espace client, devis depuis une facture, assistant, dossier en ZIP |
| Bonus 1 | Import du fichier Excel des clients en cours, fait à la main par nous |
| Bonus 2 | Mise en route d'une heure avec l'équipe, sur place ou en vidéo |
| Bonus 3 | Site de l'installateur, généré depuis ses réglages, sur une adresse SolarPilot (après l'hébergement HTTPS) |
| Garantie | Premier mois payant remboursé sur simple demande, sans justification. Coût maximal : 79 DT par client |
| Rareté (réelle) | 5 places d'essai par mois, car l'import et la mise en route sont faits à la main |
| Urgence (réelle) | Les essais démarrent le 1er et le 15 de chaque mois |

Une garantie liée à la baisse des appels serait plus forte. Elle demande de compter les appels avant le pilote : elle sera testée en janvier 2027.

## 6. Le modèle de revenus

| Étape (Hormozi) | Offre | Prix (hypothèse) | Rôle |
|---|---|---|---|
| Attraction | Démonstration sur une facture, puis essai gratuit de 30 jours | 0 DT | Faire essayer sans risque |
| Offre principale | Abonnement mensuel par entreprise, toute l'équipe incluse | 79 DT HT par mois | Revenu récurrent |
| Montée en gamme | Mise en ligne du site sur le propre nom de domaine de l'installateur (le bonus 3 utilise une adresse SolarPilot) | Frais uniques, à fixer après le pilote | Plus de revenu par client |
| Offre de repli | Paiement au dossier signé, sans abonnement | 15 DT HT par dossier passé à « Signé » | Garder les petites structures. À partir de 6 dossiers par mois, l'abonnement coûte moins cher |
| Continuité | Paiement annuel : 12 mois pour le prix de 10. Un mois offert par installateur parrainé qui devient client | 790 DT HT par an | Encaisser plus tôt, garder les clients, en gagner d'autres |

Le plan financier ne compte que l'abonnement mensuel, à 79 DT pour tous les clients. La facturation se fait à la main au début : le produit n'a pas de module de paiement.

Test du prix :
- 79 DT est proposé aux pilotes « peut-être » (au moins 2 des 3 pilotes de janvier). Si la majorité refuse à cause du prix, nous testons 59 DT.
- Les pilotes « oui, mais… » reçoivent le mois gratuit contre un témoignage, puis 59 DT ou le paiement au dossier.
- Le cas « Prix 59 DT » (section 9.6) montre l'effet d'un prix plus bas.

## 7. Trouver des clients (les quatre canaux de Hormozi)

| Canal | Action | Volume par mois (hypothèse) | Coût par mois |
|---|---|---|---|
| Contacts chauds | Installateurs déjà connus (`docs/interviews/contacts.csv`), fournisseurs, anciens camarades | 10 à 15 messages | 0 DT |
| Prospection directe | Appel ou WhatsApp aux installateurs agréés (liste de l'ANME). Proposition : une démonstration de 10 minutes sur une de leurs factures | 30 à 40 contacts | temps |
| Contenu gratuit | Posts Facebook et LinkedIn : une règle PROSOL sourcée par post, une vidéo courte du suivi d'un dossier | 8 posts | 0 DT |
| Publicité | Facebook, ciblée sur les entreprises du solaire | | 150 DT |
| Recommandation | Un mois offert par installateur parrainé qui paie | | 79 DT par parrainage réussi |
| Partenaires | Distributeurs de matériel, chambre professionnelle du photovoltaïque | 1 rencontre par trimestre | déplacements |

Entonnoir visé (hypothèse, à mesurer) :

| Période | Contacts | Démonstrations | Essais | Clients payants |
|---|---|---|---|---|
| Février à mai 2027 | 40 | 8 | 4 | 2 |
| À partir de juin 2027 | 50 | 10 | 5 | 3 |

Taux supposés : 20 % des contacts acceptent une démonstration, 50 % des démonstrations mènent à un essai, 50 à 60 % des essais deviennent payants.

Coût pour gagner un client : la publicité et les déplacements coûtent 300 DT par mois, pour 2 à 3 clients, soit 100 à 150 DT par client. Le plan financier retient 200 DT, par prudence.

## 8. Le fonctionnement

### 8.1 L'équipe

| Personne | Rôle | Temps |
|---|---|---|
| [Nom], étudiant(e) IA2 à l'ENISo | Produit, vente, mise en route, support | [à préciser] |
| Commercial(e), plus tard | Vente, à la commission | Après 28 clients |

### 8.2 La mise en route d'un installateur

| Jour | Action |
|---|---|
| J0 | Démonstration sur une facture de l'installateur, nom du client masqué |
| J1 | Import de son fichier Excel par nous |
| J2 | Mise en route d'une heure avec l'équipe, création des comptes |
| J7 | Point d'usage : dossiers à jour, clients qui ouvrent leur lien |
| J25 | Appel de fin d'essai : abonnement mensuel, annuel ou paiement au dossier |

Capacité : 5 mises en route par mois, environ 3 heures chacune.

### 8.3 Les moyens techniques

| Besoin | Solution | État |
|---|---|---|
| Application | Streamlit (CRM, espace client), tornado (site), SQLite | Fait |
| Hébergement | Serveur avec HTTPS, sauvegardes chiffrées | À faire avant le premier client |
| IA | Gemini 3.5 Flash-Lite, offre payante | À faire. Aujourd'hui offre gratuite, pour la démonstration seulement |
| Changement de fournisseur d'IA | Banc d'essai qui compare plusieurs modèles (`benchmarks/llm_study.py`) | Fait |
| Support | WhatsApp, jours ouvrables | À organiser |

## 9. Le plan financier

### 9.1 Hypothèses

| Hypothèse | Valeur | Nature | Source ou justification |
|---|---|---|---|
| Prix | 79 DT HT par mois et par entreprise | hypothèse | Haut de la fourchette de 50 à 80 DT du profil cible (section 3.2) |
| Coût de l'IA par lecture de facture | 0,0009 $ (moins de 0,01 DT) | mesuré | Banc d'essai du 24/11/2026, 6 lectures, tarif payant. Les autres appels IA (contrôle des pièces) ne sont pas mesurés |
| Coût variable par client | 2 DT par mois | hypothèse large | IA, stockage, divers |
| Coûts fixes | 600 DT par mois | hypothèse | Détail en 9.2 |
| Création de l'entreprise | 1 000 DT, en décembre 2026 | hypothèse | À vérifier |
| Nouveaux clients payants | 0 en décembre et janvier (pilotes gratuits), 2 par mois de février à mai, 3 par mois ensuite | hypothèse | 5 essais par mois au plus (section 8) |
| Perte de clients | 5 % par mois, dès le premier mois | hypothèse | Durée de vie moyenne : 20 mois |
| Coût pour gagner un client | 200 DT | hypothèse prudente | Le budget prévu donne 100 à 150 DT (section 7). Le temps du porteur n'est pas compté |
| Salaire du porteur | 0 DT la première année | choix | 1 500 DT par mois à partir de 28 clients |

### 9.2 Coûts fixes mensuels

| Poste | DT par mois |
|---|---|
| Hébergement HTTPS, sauvegardes, nom de domaine | 60 |
| Publicité Facebook | 150 |
| Déplacements pour les démonstrations | 150 |
| Comptable | 120 |
| Téléphone et internet | 50 |
| Divers, dont les mois d'essai | 70 |
| **Total** | **600** |

### 9.3 Seuil de rentabilité

Marge par client : 79 − 2 = 77 DT par mois.

| Cas | Clients payants nécessaires |
|---|---|
| Couvrir les coûts fixes, sans salaire (600 ÷ 77 = 7,8) | 8 |
| Avec un salaire de 1 500 DT par mois (2 100 ÷ 77 = 27,3) | 28 |
| Au prix de 59 DT, sans salaire | 11 |
| Au prix de 59 DT, avec salaire | 37 |

### 9.4 Valeur d'un client

Règle de Hormozi : la marge gagnée sur toute la durée de vie d'un client doit valoir au moins 3 fois le coût pour le gagner.

| Cas | Perte par mois | Durée de vie | Marge sur la durée de vie | Coût pour gagner un client | Rapport | Coût remboursé en |
|---|---|---|---|---|---|---|
| Base | 5 % | 20 mois | 1 540 DT | 200 DT | 7,7 | 2,6 mois |
| Perte de clients × 2 | 10 % | 10 mois | 770 DT | 200 DT | 3,9 | 2,6 mois |
| Coût d'acquisition × 2 | 5 % | 20 mois | 1 540 DT | 400 DT | 3,9 | 5,2 mois |
| Les deux × 2 | 10 % | 10 mois | 770 DT | 400 DT | 1,9 | 5,2 mois |

Le rapport reste au-dessus de 3 si une seule des deux hypothèses double. Si les deux doublent, il tombe à 1,9. La règle à surveiller : perte mensuelle × coût d'acquisition ≤ 25,7 DT (cas de base : 5 % × 200 DT = 10 DT).

### 9.5 Première année, mois par mois (cas de base)

| Mois | Nouveaux clients payants | Clients actifs | Chiffre d'affaires (DT) | Coûts (DT) | Résultat du mois (DT) | Trésorerie cumulée (DT) |
|---|---|---|---|---|---|---|
| déc. 2026 | 0 | 0,0 | 0 | 1 600 | −1 600 | −1 600 |
| janv. 2027 | 0 | 0,0 | 0 | 600 | −600 | −2 200 |
| févr. | 2 | 2,0 | 158 | 604 | −446 | −2 646 |
| mars | 2 | 3,9 | 308 | 608 | −300 | −2 946 |
| avr. | 2 | 5,7 | 451 | 611 | −161 | −3 106 |
| mai | 2 | 7,4 | 586 | 615 | −29 | −3 135 |
| juin | 3 | 10,0 | 794 | 620 | 174 | −2 961 |
| juil. | 3 | 12,5 | 991 | 625 | 366 | −2 595 |
| août | 3 | 14,9 | 1 179 | 630 | 549 | −2 047 |
| sept. | 3 | 17,2 | 1 357 | 634 | 722 | −1 324 |
| oct. | 3 | 19,3 | 1 526 | 639 | 887 | −437 |
| nov. 2027 | 3 | 21,3 | 1 687 | 643 | 1 044 | 607 |

Sur l'année : 26 nouveaux clients, 21,3 clients actifs à la fin, 9 036 DT de chiffre d'affaires, 607 DT de résultat. Le mois de décembre compte la création de l'entreprise. Premier mois positif : juin 2027. Trésorerie cumulée positive : novembre 2027. Les clients actifs ont des décimales, car la perte de 5 % est une moyenne.

### 9.6 Si les hypothèses sont fausses (année 1)

| Cas | Clients à la fin | Chiffre d'affaires | Résultat | Trésorerie la plus basse | Premier mois positif |
|---|---|---|---|---|---|
| Base | 21,3 | 9 036 DT | 607 DT | −3 135 DT | juin 2027 |
| Prix 59 DT | 21,3 | 6 748 DT | −1 681 DT | −3 543 DT | juil. 2027 |
| Ventes − 30 % | 14,9 | 6 325 DT | −2 035 DT | −3 633 DT | juil. 2027 |
| Coûts fixes + 30 % | 21,3 | 9 036 DT | −1 553 DT | −4 221 DT | juil. 2027 |
| Perte de clients 10 % par mois | 17,7 | 7 947 DT | −454 DT | −3 206 DT | juin 2027 |
| Tout à la fois | 12,4 | 4 154 DT | −6 346 DT | −6 346 DT | aucun : la trésorerie baisse encore au 12e mois |

Un seul risque à la fois rend la première année négative, mais les mois deviennent positifs dès l'été 2027. Tous à la fois, le projet ne tient pas sans changer de cible, de prix ou de coûts.

### 9.7 Besoin de financement

| Cas | Montant | Raison |
|---|---|---|
| Base | 3 500 DT | Trésorerie la plus basse : −3 135 DT, en mai 2027 |
| Un risque à la fois | 4 500 DT | Pire cas : −4 221 DT (coûts fixes + 30 %) |
| Tous les risques à la fois | Non couvert | −6 346 DT au 12e mois, et la trésorerie baisse encore |

Sources possibles : apport personnel, prix de concours de startups, avantages du label Startup Act (à vérifier).

### 9.8 Ce que cela veut dire

- Le projet ne paie pas de salaire la première année, et son résultat est mince : 607 DT.
- Le prix est le levier le plus fort : 10 DT de plus par mois et par client valent environ 1 100 DT de chiffre d'affaires la première année.
- Le salaire de 1 500 DT par mois demande 28 clients. Au rythme de 3 nouveaux clients par mois, ce cap arrive vers mars 2028.
- Avec 3 nouveaux clients par mois et 5 % de perte, le nombre de clients plafonne à 60 (3 ÷ 0,05), soit 4 740 DT de chiffre d'affaires par mois. Pour dépasser ce plafond, il faut plus de nouveaux clients (un commercial, les parrainages) ou moins de pertes.

## 10. Le cadre juridique (à vérifier)

| Sujet | Ce qu'il faut faire | Statut |
|---|---|---|
| Forme de l'entreprise | SUARL ou statut d'auto-entrepreneur | À vérifier |
| Label Startup Act (loi n° 2018-20 du 17 avril 2018) | Demander le label et ses avantages | À vérifier |
| Données personnelles (loi organique n° 2004-63 du 27 juillet 2004, INPDP) | Déclarer le traitement. Vérifier les règles d'envoi de données hors de Tunisie (IA de Google, hébergement) | À vérifier |
| Offre payante de Gemini | Vérifier que les données des clients ne servent pas à entraîner les modèles | À vérifier |
| Contrat avec l'installateur | Conditions d'utilisation. L'installateur reste responsable des données de ses clients ; SolarPilot les traite pour lui | À rédiger |

## 11. Les risques

| Risque | Ce qui nous alerterait | Réponse |
|---|---|---|
| Les installateurs ne paient pas | La majorité des pilotes « peut-être » refuse 79 DT | Viser les installateurs avec commerciaux. Test à 59 DT. Offre au dossier signé pour les petites structures |
| L'équipe de l'installateur abandonne l'outil, comme Odoo | Dossiers non mis à jour au point J7 | Import fait pour elle, mise en route, écrans faits pour le téléphone |
| Fuite de données (CIN, contrats, factures) | | Avant le premier vrai client, corriger ce que l'audit de sécurité a relevé (liste en section 2) |
| Erreur de l'IA | Pièce mal reconnue, facture mal lue | L'IA ne valide jamais une pièce seule : l'installateur valide. L'assistant client n'utilise pas l'IA et transmet les questions sensibles |
| Les règles PROSOL changent | Nouveau manuel de la STEG, nouvelle annonce | Règles dans `data/prosol.json`, avec source et date. Les montants se mettent à jour sans changer le code |
| Le programme PROSOL ralentit | Moins de nouveaux dossiers | Les dossiers en attente demandent encore plus de suivi. Étendre aux installations hors PROSOL |
| Dépendance à Google pour l'IA | Hausse de prix, panne | Le banc d'essai permet de changer de fournisseur |
| Une seule personne | Maladie, fin des études | 193 tests automatiques, documentation dans `docs/`, code sur un dépôt privé |
| Un intégrateur adapte Odoo à PROSOL | Offre locale concurrente | Avance sur le métier : facture STEG, darija, espace client. Plus simple. Prix bas |

## 12. Les étapes

| Date | Étape | Critère de passage |
|---|---|---|
| 01/12/2026 | Soutenance et démonstration | |
| Décembre 2026 | Corrections de sécurité (liste en section 2). Création de l'entreprise. Liste des installateurs agréés demandée à l'ANME. 5 installateurs contactés | 3 pilotes acceptent, dont au moins 2 « peut-être » |
| Janvier 2027 | Hébergement HTTPS, offre payante de l'IA, démarches INPDP. Pilotes gratuits. Comptage des appels clients | Les 3 pilotes utilisent l'outil chaque semaine |
| Février 2027 | Premiers clients payants | Les pilotes « peut-être » paient 79 DT |
| Mars à mai 2027 | 2 nouveaux clients par mois. Test du paiement au dossier. Option batterie dans le devis | Perte de clients sous 10 % par mois |
| Juin 2027 | Premier mois rentable (10 clients) | Résultat du mois positif |
| Novembre 2027 | Trésorerie cumulée positive | |
| Mars 2028 | 28 clients : premier salaire | |

Règle de décision : si en mars 2027 les pilotes « peut-être » ne paient pas 79 DT, nous testons 59 DT. S'ils ne paient pas 59 DT, nous revoyons la cible avant d'aller plus loin.

## 13. Ce qu'il reste à vérifier

| Ordre | Hypothèse | Comment la vérifier | Seuil pour continuer |
|---|---|---|---|
| 1 | Le prix (50 à 80 DT par mois pour la cible) | Questions 15 à 19 du guide pendant les démonstrations, puis réponse à la fin de l'essai | La majorité des pilotes « peut-être » paie 79 DT |
| 2 | L'outil est assez simple pour être gardé, à l'inverse d'Odoo | Dossiers mis à jour chaque semaine par les commerciaux | Dossiers à jour au point J7 et à la fin de l'essai |
| 3 | Les clients appellent souvent sur l'avancement | Appels comptés 2 semaines avant, puis pendant le pilote (question 7 du guide) | Les appels baissent |
| 4 | Le suivi prend plus de temps que le devis | Temps noté pendant une semaine | |
| 5 | Les clients utilisent l'espace client | Part des clients qui ouvrent leur lien. Part des documents reçus par l'espace plutôt que par WhatsApp | La moitié des clients ouvre son lien |
| 6 | L'option batterie aide à signer | Part des devis des pilotes avec une batterie demandée | |
| 7 | La taille du marché | Liste des installateurs agréés de l'ANME | |
| 8 | Les règles PROSOL P1 à P7 (`docs/interviews/guide.md`) | Un installateur ou l'ANME | |

## 14. Sources

Règles PROSOL :
- STEG, Manuel des procédures PROSOL ELEC Économique, version du 01/10/2025 : https://www.steg.com.tn/system/files/pdf/Manuel_des_procedures_homologation_kit%20_PV.pdf
- Statut de chaque règle utilisée par l'application (vérifié ou à confirmer) : `data/prosol.json`

Marché :
- WebManagerCenter (avec TAP), 22/04/2026 : https://www.webmanagercenter.com/2026/04/22/565294/energie-solaire-en-tunisie-450-mw-installes-sur-les-toits-des-menages-via-prosol-elec/
- Webdo, 09/09/2026 : https://www.webdo.tn/fr/actualite/national/energie-solaire-plus-de-150-000-installations-et-420-mw-raccordes-au-reseau-basse-tension/403753/
- L'Économiste Maghrébin, 31/07/2026 : https://www.leconomistemaghrebin.com/2026/07/31/credits-3-10-ans-permettre-tunisiens-passer-solaire/
- WebManagerCenter (avec TAP), 29/07/2026 : https://www.webmanagercenter.com/2026/07/29/570742/photovoltaique-la-chambre-nationale-reclame-un-cadre-fiscal-plus-favorable-et-des-procedures-simplifiees/
- WebManagerCenter, 23/07/2026, batteries autorisées par la STEG (à confirmer) : https://www.webmanagercenter.com/2026/07/23/570507/photovoltaique-residentiel-la-steg-autorise-enfin-linstallation-de-batteries-de-stockage/
- Business News, 09/10/2026, titre seulement : https://businessnews.com.tn/2026/10/09/energies-renouvelables-le-secteur-reclame-la-suppression-des-droits-de-douane-sur-les-batteries-et-les-panneaux-solaires/1422005/

Concurrence (recherche du 30/11/2026) :
- La Fabrique du Net, CRM pour le secteur de l'énergie : https://www.lafabriquedunet.fr/logiciels/productivite/crm/crm-energie/
- La Fabrique du Net, fiches iColl et Reonic : https://www.lafabriquedunet.fr/logiciel/icoll et https://www.lafabriquedunet.fr/logiciel/reonic
- Dasolo, Odoo pour les installateurs solaires : https://www.dasolo.ai/fr/blog/odoo-par-secteur-8/odoo-installateurs-solaires-devis-pose-maintenance-292
- Bitrix24 : https://www.bitrix24.com/tools/crm/industries/crm-for-solar-companies.php
- ClickUp : https://clickup.com/p/crm-software/solar-panel-installer
- OpenSolar : https://www.opensolar.com ; PVsyst : https://www.pvsyst.com

Produit :
- Banc d'essai de la lecture de facture : `benchmarks/results/2026-11-24_193110/summary.md`

Méthode :
- Alex Hormozi, *$100M Offers* (2021), *$100M Leads* (2023), *$100M Money Models* (2025).
