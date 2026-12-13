# Calibration des pictogrammes — mail Veille vs Météo-France

Registre **persistant** des comparaisons entre le picto de la grille 48 h du mail
(dérivé d'AROME par `code_wmo_diagnostic`/`serie_code_temps_mf`) et le picto
**officiel** de [MF.com](https://meteofrance.com/previsions-meteo-france/pleine-fougeres/35610).

**Les pictogrammes MF.com font foi** (référence). On ajuste notre dérivation pour
**coller à MF** ; les règles maison (ex. « éclaircies ») sont des **guides**, pas des
absolus — quand un guide s'écarte de MF, MF gagne.

But : repérer les **biais systématiques** et ajuster **progressivement** — jamais sur
un seul jour. Un écart isolé peut venir du run (AROME ~02 Z vs blend MF ~08 h) ou de
la curation MF (WWMF, absent du portail-api), pas forcément d'un seuil.

## Rappel du moteur

| Nébulosité totale | Icône | Libellé |
|---|---|---|
| ≤ 13,8 % | `Sun` ☀️ | Ensoleillé |
| ≤ 54,3 % | `LightCloud` 🌤️ | Peu nuageux |
| ≤ 65,8 % | `PartlyCloud` ⛅ | Partiellement nuageux |
| > 65,8 % | `Cloud` ☁️ | Couvert |

- Seuils : `_SEUILS_NEBULOSITE_PCT = (13.8, 54.3, 65.8)` (`temps_sensible.py`) —
  recalibrés le **2026-09-03** depuis les bornes MET Norway d'origine
  `(13, 38, 86)` (voir entrée de journal correspondante).
- Réduction cirrus : si pluie nulle **et** couches basse + moyenne ≤ 13,8 % → **ensoleillé** (cirrus transparent, quel que soit le recouvrement total).
- Agrégation 6 h : **sévérité max** (`code_dominant_fenetre`) — le pire des 6 créneaux.
  Ciel sec (pas d'événement dans la tranche) : **Random Forest** si les 7 features
  sont disponibles (**2026-09-30**, voir entrée de journal) ; à défaut, seuillage +
  garde-fou éclaircies.
- Orage : **Vigilance seule** (jamais dérivé du modèle).

## Synthèse des biais observés (à ce jour)

- **Tendance « trop couvert »** sur les tranches que MF cure en « peu nuageux »
  (1 cas : 2026-06-20).
- **Correctif appliqué (2026-06-20)** : agrégation 6 h passée de « sévérité max »
  à **deux voies** — ciel sec mixte → éclaircies (partiellement nuageux), événement
  pluie/orage toujours signalé (`code_dominant_fenetre`). Devrait corriger le biais
  quand le ciel AROME était *mixte* sur la tranche ; à **vérifier** au prochain mail
  via le log `PICTO-DIAG` (si la tranche était *uniformément* couverte, le picto
  restera « couvert » — alors ce sera AROME plus pessimiste que MF, pas l'agrégation).
- **Seuils de nébulosité recalibrés (2026-09-03)** — le biais résiduel
  « trop couvert » (+0,59 en moyenne sur 252 tranches, réparti juin→sept.,
  toutes fenêtres horaires) venait des bornes `(13, 38, 86)` elles-mêmes, pas de
  l'agrégation. Passées à `(13,8, 54,3, 65,8)` par Differential Evolution
  (`calibration/optimize.py`). **À vérifier au prochain mail.**

### Leviers restants
- Seuils de nébulosité recalibrés le 2026-09-03 (levier utilisé, voir ci-dessus)
  — **confirmés tenir** sur les 17 tranches post-recalibration (06→13/09,
  voir entrée du 2026-09-13) ; ré-ouvrir seulement si un biais *répété*
  réapparaît sur un échantillon plus large.

## Journal des comparaisons

### 2026-12-13 — Réentraînement du RF évalué : pas de gain, modèle du 30/09 conservé

Question posée par Alexis : le RF n'avait pas été réentraîné depuis le 30/09
(geste manuel, aucun rappel). 187 tranches ciel nouvelles (oct. 110, nov. 61,
déc. 16), dont toute l'arrière-saison absente de l'entraînement. Mesure par
`calibration/valider_rf_nebulosite.py` (fenêtre croissante : train < mois M,
test = M), tout hors échantillon pour le RF prod :

| Mois | n | Seuillage | RF prod | Candidat réentraîné |
|---|---|---|---|---|
| 2026-10 | 110 | 0,500 | 0,418 | 0,418 |
| 2026-11 | 61 | 0,492 | 0,492 | 0,492 |
| 2026-12 | 16 | 0,125 | 0,125 | 0,062 |
| **Cumul** | **187** | **0,465** | **0,417** | **0,412** |

Δ MAE (candidat − prod) = −0,005, IC95 bootstrap [−0,032 ; +0,021] : pas de
gain démontré (7 tranches sur 187 changent de prédiction). **Modèle conservé.**

À retenir : le RF prod tient hors échantillon (0,417 vs 0,392 en validation
de septembre ; −10 % vs seuillage). Mais son avantage vient d'octobre ; en
novembre il ne fait pas mieux que le seuillage, et le biais devient négatif
(sous-classement, −0,13). Novembre-décembre est trop court pour conclure ; à
refaire en fin d'hiver. Règle désormais : à chaque discussion de calibration,
relancer `valider_rf_nebulosite.py` et proposer le réentraînement si l'IC95
exclut 0.

### 2026-09-30 — Décision : Random Forest adopté pour la tranche « ciel sec »

Suite à l'entrée précédente (biais émergent, DE bloquée sur ses bornes),
comparaison en **validation temporelle** (train juin-août, n=223 / test
septembre, n=74 — le régime le plus récent) :

| Candidat | MAE test |
|---|---|
| Seuils actuels (13,8/54,3/65,8), non refit | 0,514 |
| DE refit sur train, bornes actuelles | 0,514 (seuils quasi identiques) |
| DE refit sur train, bornes élargies | 0,514 (seuils différents, même score) |
| + override brouillard (visibilité, seuil optimisé) | 0,608 — **pire** |
| Random Forest (7 features AROME) | **0,392** |

Deux conclusions : (1) **ce n'est pas un problème de seuils** — aucun jeu de
seuils, même sur des bornes très larges, ne fait mieux que 0,514 ; la règle à
3 paliers plafonne structurellement sur ce régime. (2) L'hypothèse brouillard
(entrée du 2026-09-30 précédente) ne tient pas à l'épreuve : l'override
dégrade la MAE. Seul un Random Forest à 7 features (`cc_avg`, `cc_low_avg`,
`cc_mid_avg`, `precip_sum`, `temp_c_avg`, `visi_m_min`, `humi_avg`) réduit
vraiment l'erreur (-24 %).

**Décision (Alexis, 2026-09-30)** : « Il faut faire en sorte que le modèle
soit plus performant, c'est ça qui guide les décisions. » Le RF est adopté en
production. Clarification actée sur le principe n°6 (« pas de boîte noire ») :
il porte sur la **transparence de la méthodologie** (script d'entraînement
publié, donnée de calibration publique, validation reproductible), pas sur le
type de modèle — un Random Forest documenté n'est pas plus « boîte noire »
qu'un seuillage si sa donnée d'entraînement et sa procédure de validation
sont ouvertes.

**Intégration** (scope volontairement étroit, cf. `temps_sensible.py` et
`apps/shared/pictograms.py`) :
- Entraîné par `calibration/train_nebulosite_rf.py` sur les 280 tranches
  ciel à 7 features complètes (source `hora_diag`), sérialisé dans
  `src/meteo_socle/indices/data/nebulosite_rf.joblib` (committé, reproductible
  depuis `data/calibration/dataset.csv`).
- N'intervient **qu'à l'agrégation 6 h** (`code_dominant_fenetre`), pas
  heure par heure (le RF a été entraîné et validé sur des agrégats de
  fenêtre, pas des instantanés horaires — les utiliser à l'échelle horaire
  serait hors du périmètre validé).
- N'intervient **que si aucun événement** (pluie/orage/brouillard, code ≥ 45)
  n'est présent dans la fenêtre — la voie « événement » (sévérité max) reste
  inchangée, jamais masquée par le RF.
- **Repli automatique** sur le seuillage + garde-fou éclaircies si une des 7
  features manque (ex. anciennes lignes `PICTO-DIAG` sans visibilité/humidité) —
  jamais d'exception, le RF est un raffinement, pas un prérequis.
- Seuls les 2 points d'agrégation AROME 48 h calibrés dans ce registre
  (`_bloc_grille_indicateurs_48h`, `_tendance_texte_48h`) sont branchés.
  `codes_dominants_par_jour` (fenêtre journalière 8h-20h, jamais validée à
  cette granularité) et `apps/veille/semaine.py` (ARPEGE/ECMWF, modèle et
  features différents, jamais calibrés ici) sont **volontairement exclus** —
  substitution non vérifiée sur ces chemins, cf. doctrine.

**Suivi post-déploiement — 2026-10-05** : premières tranches **réellement**
hors échantillon (postérieures à l'entraînement du 30/09), n=12 (02→04/10).
RF : 16,7 % d'erreur (2/12) ; seuillage : 41,7 % (5/12). Cohérent avec la
validation de septembre — pas de signal défavorable, mais échantillon encore
trop petit pour conclure (doctrine « jamais sur un seul jour »). À
recalculer régulièrement à mesure que le pipeline accumule des tranches
post-30/09.

**À vérifier au prochain mail** (comparaison visuelle vs MF.com) et à
surveiller sur la suite du pipeline de calibration : le RF est figé au
30/09 (280 tranches) — le pipeline continue d'accumuler des tranches
(`calibration/run_pipeline.sh`), mais **ne le réentraîne pas automatiquement**
— un ré-entraînement est un geste explicite (`train_nebulosite_rf.py`), à
reprendre après un volume significatif de nouvelles tranches ou si un biais
réapparaît.

### 2026-09-30 — Biais émergent (sous-classement, sens inverse) ; pas d'action

Depuis la recalibration du 09-03, la MAE dérive doucement à seuils constants :
0,44 (09-23) → 0,447 → 0,45 → 0,455 → 0,46 → 0,466 → **0,468** (09-30, 297 tranches
ciel). Biais signé (`pred - mf_wmo`) par mois : juin +0,03 (n=38), juillet -0,01
(n=86), août **-0,15** (n=99), septembre **-0,19** (n=74). Depuis le 09-03
seul : **-0,217** (n=46). **Sens inverse** du biais « trop couvert » (+0,59)
d'avant recalibration : on sous-classe maintenant par rapport à MF (on dit
moins nuageux qu'eux), et ça se creuse mois après mois.

**Pas d'action appliquée.** La Differential Evolution converge vers
`s1=1,9 / s2=54,2 / s3=94,8` (gain +0,010) — mais `s1` et `s3` collent aux
bornes de recherche (1,0 / 95,0), signe que ce n'est **pas un vrai optimum**
mais la règle à 3 seuils qui ne peut plus absorber le nouveau régime. Même
symptôme observé le 20/09 et le 24/09 (avant le fix perte-de-données) — donc
pas un artefact du bug de dataset, un vrai signal qui dure.

**Piste non confirmée** : `humi_avg` (0,071) et `visi_m_min` (0,057) montent
légèrement dans les feature importances RF (OOB 0,731, cc_avg/cc_low_avg
toujours dominants à 68 %). Hypothèse : brouillard/grisaille d'automne que la
nébulosité AROME seule ne capte pas mais que MF classe « couvert ». **Pas
vérifiée** — nécessite de regarder des cas concrets (heure par heure,
visibilité vs code MF) avant de conclure.

**Décision** : biais répété et généralisé (3 mois, direction constante) →
condition de réouverture du levier remplie. Mais pas de recalibration DE tant
qu'elle bute sur les bornes — élargir les bornes changerait la nature de la
règle (ex. s3=95 revient à ne plus jamais dire « couvert » sauf ciel
quasi-total). À trancher avec Alexis : soit élargir les bornes DE et
accepter une règle plus permissive sur "couvert", soit ajouter une feature
brouillard (visibilité) plutôt que de forcer la règle nébulosité seule.

### 2026-09-13 — Rattrapage post-recalibration (269 tranches ciel) ; seuils confirmés

Suite au recalibrage du 09-03, la crontab locale (~39 % d'exécution, poste souvent
éteint) n'a accumulé que **17 nouvelles tranches ciel** en 10 jours (06/09 → 13/09).
Rejoué `optimize.py` sur l'ensemble (269 tranches, dataset complet 323 lignes).

**MAE actuelle stable** : 0,45 (vs 0,444 annoncée au 09-03 sur 252 tranches — cohérent,
léger bruit d'échantillon). Differential Evolution ne trouve **aucun gain** :
`s1=14,4 s2=54,6 s3=65,2 s_circ=15,0` vs seuils en place `(13,8 / 54,3 / 65,8 / 13,8)`,
gain +0,000 (marginal, < 0,01) → **seuils actuels OK, aucun changement reporté**.

Random Forest (OOB 0,714, n=269) confirme `cc_avg`/`cc_low_avg` toujours prédicteurs
dominants (65 % d'importance cumulée) — structure de règle inchangée, cohérent avec
l'analyse du 09-03 (OOB 0,71/66 %).

**Biais signé sur les 17 tranches post-recalibration seules** : -0,294 (dispersé :
+2, -1, -2, -1, reste à 0 ; 65 % d'accord exact) — **pas** de retour du biais
« trop couvert » (+0,59) d'avant recalibration, et les écarts vont dans les deux sens
→ pas de biais répété unidirectionnel identifiable sur cet échantillon. Trop petit
(17 pts, doctrine « jamais sur un seul jour ») pour trancher, mais **aucun signal
d'alerte** ; rien à actionner. À revoir quand le dataset post-recalibration atteindra
une taille comparable au lot initial (252 tranches).

### 2026-09-03 — Rattrapage du pipeline ML (252 tranches) ; recalibration des seuils

Le registre manuel ci-dessous s'était arrêté au 22/06, mais `calibration/run_pipeline.sh`
a continué d'accumuler des tranches labellisées MF automatiquement (24/06 → 02/09,
crontab locale, ~39 % d'exécution effective — poste souvent éteint). Rattrapage :
`optimize.py` rejoué sur les 252 tranches disponibles (hors orage, filtré Vigilance).

**Confusion (seuils d'alors, 13/38/86) :**

| MF \\ nous | Clair | Peu nuageux | Partiel | Couvert |
|---|---|---|---|---|
| Clair (0) | 77 | 33 | 24 | 5 |
| Peu nuageux (1) | 6 | 7 | 28 | 5 |
| Partiel (2) | 0 | 1 | 19 | 28 |
| Couvert (3) | 0 | 0 | 6 | 13 |

Biais moyen **+0,59** (sur-classement systématique vers plus couvert que MF) ;
46 % d'accord exact seulement. Vérifié **non lié** à un artefact ponctuel :
- par source de log : hora_diag (n=217) +0,56, picto_diag (n=35, ancien format) +0,77
  → présent dans les deux formats, pas introduit par la bascule HORA-DIAG (24/06).
- par mois : juin +0,73, juillet +0,49, août +0,61, sept. +0,55 → jamais nul.
- par fenêtre : après-midi +0,43, matin/nuit +0,65, soir +0,62 → présent partout.

Biais **répété et généralisé** → seuils recalibrés (Differential Evolution) :
`(13, 38, 86)` → `(13,8, 54,3, 65,8)`. MAE ordinale 0,476 → 0,444 sur les 252 tranches.
Random Forest (OOB 0,71) confirme `cc_avg`/`cc_low_avg` comme prédicteurs dominants
(66 % d'importance cumulée) — pas de feature manquante suggérant une autre cause.

Appliqué dans `temps_sensible.py` (`_SEUILS_NEBULOSITE_PCT`), tests mis à jour
(1 cas de fidélité MET Norway, entrée 50 %, change de classe : `PartlyCloud` →
`LightCloud`), ADR-0013 amendé. **À vérifier au prochain mail** (comparaison
visuelle vs MF.com par Alexis, cf. discipline « pas d'eyeball automatisé »).

### 2026-06-24 (après-midi) — cirrus → ensoleillé (corrigé) ; écart Jeu matin = modèle

Run 16:30Z (fetch 16:40 UTC), MF.com capturé 16:50 CEST.

| Tranche | Codes | Nous | MF.com | |
|---|---|---|---|---|
| Mer 24 Soir | [0,0,0,1,1,1] 50 % cirrus bas 0 moy 0 | 🌤️ Peu nuageux | 🌙 Dégagé | Résidu cirrus → **corrigé** |
| Jeu 25 Nuit | [1,1,1,1,1,1] 95 % cirrus bas 0 moy 0 | 🌤️ Peu nuageux | 🌙 Dégagé | Résidu cirrus → **corrigé** |
| Jeu 25 Matin | [1,3,3,3,1,1] 99 % tot, moy 43 % | ⛅ Partiel. | 🌤️ Peu nuageux | Écart modèle (voir ci-dessous) |
| Jeu 25 Après-midi | [3,3,1,1,1,95] 0.3 mm | ⛈️ Orage | ⛈️ Orage | ✅ |
| Jeu 25 Soir | [95,95,95,95,95,1] 5.9 mm | ⛈️ Orage | ⛈️ Orage | ✅ |

**Biais cirrus confirmé 4ᵉ jour** (30, 50, 80, 95 % → MF dégagé, nous peu nuageux) →
**correctif appliqué** : `nebulosite >= 1` + `nebulosite = 0` dans `symbole_metno`.
Désormais tout ciel cirrus pur (bas ≤ 13 %, moy ≤ 13 %, pluie nulle) → **ensoleillé**.

**Jeu 25 Matin** : AROME montre moy=43 % avg (altocumulus réel sur certaines heures :
codes 3 → couvert), MF dit peu nuageux. Vraisemblablement **différence de run**
(MF blende WWMF / run 12Z plus récent). 1 cas isolé, pas de levier règle à actionner.

### 2026-06-23 (après-midi) — tous correctifs OK ; résidu cirrus fin (non actionné)

Mail après-midi colle à MF : Mar soir/Mer nuit ☀️/🌙 (= MF), Mer soir peu nuageux
(= MF voilé), **aucun orage** peint (codes sans 95 ; orage disparu chez MF aussi),
canicule **rouge** captée. Cirrus fix OK (Mer matin 50 % cirrus → peu nuageux, plus
« partiel »).

**Résidu mineur (non actionné)** : sur **cirrus fin** (30-50 %), on rend « peu nuageux »
là où MF va jusqu'à « ensoleillé » (Mer matin/a-m). MF gradue (cirrus fin → ensoleillé,
épais → peu nuageux) ; nous = uniforme « peu nuageux ». 1 cran, sur J+1 → à surveiller
si ça se répète sur des créneaux proches (sinon over-fit).

### 2026-06-23 (matin) — garde-fou orage validé ; biais cirrus corrigé

Garde-fou orage **OK** : aucun orage peint sur mardi ensoleillé (les seuls `95` sont
Mer soir sur les heures nuageuses ; l'heure claire en tête est gated). Vigilance
rouge captée (`max=Rouge | Canicule:Rouge`).

**Biais cirrus confirmé 3ᵉ jour → corrigé** : `tot 79-93 % / bas 0 / moy 0` = cirrus
seul. On rendait « partiellement nuageux », MF rend « peu nuageux/ensoleillé ». La
réduction « nuages hauts » ne visait que > 86 % (nébulosité 3) ; **élargie à ≥ 38 %**
(nébulosité 2) et **descendue à peu nuageux** (1, pas 2). Un vrai nuage bas n'est pas
touché. Effet : Mar matin (79 % cirrus) → peu nuageux (= MF), au lieu de partiel.

### 2026-06-22 (après-midi/soir) — garde-fou orage (overlay gated par le ciel)

Vigilance toujours rouge (`VIGIL-DIAG max=Rouge | émission=14:04Z | Canicule:Rouge`).
Écart picto orage : Lun soir nous ⛈️ Orage vs MF 🌤️ Peu nuageux.

**Vérification forecast (PAR HEURE MF)** : cette nuit MF = peu nuageux, « pas de
précipitations », 32→24° ; notre AROME = quasi-dégagé (2 %), 0 mm. **Les deux prévis
concordent (nuit calme)** → l'écart est une **différence de règle** (overlay Vigilance
sur ciel clair), pas un décalage de prévi. NB : AROME est à **0 mm sur TOUS** les
créneaux orage (Lun soir ET Mar a-m/soir) → drier que MF → **on ne peut pas brancher
l'orage sur la précip AROME** (sinon on perdrait l'orage de mardi).

**Correctif** : l'overlay orage Vigilance est désormais **gated par le ciel** — pas
peint sur une heure au ciel confirmé dégagé (code 0/1) ; gardé sur nuageux (≥ 2),
pluvieux (≥ 45) ou inconnu (`<NA>`, prudence). Effet : Lun soir (2 %) → plus d'orage
(= MF) ; Mardi (37-99 %) → orage gardé (= MF). Le **risque** reste au tableau Vigilance.

### 2026-06-22 (matin) — 5/5 sur les pictos + vigilance ROUGE captée

Pictos collent à MF.com sur toutes les tranches comparables :

| Tranche | codes | Nous | MF.com | |
|---|---|---|---|---|
| Lun matin | [0,0,0,0,0,0] | ☀️ Ensoleillé | ☀️ Ensoleillé | ✅ |
| Lun a-m | [0,0,0,95,95,95] | ⛈️ Orage (Vigi) | ⛈️ Orage | ✅ |
| Lun soir | [95,95,95,2,2,1] | ⛈️ Orage | ⛈️ Orage | ✅ |
| Mar matin | [0,0,2,2,2,1] | 🌤️ Peu nuageux | 🌤️ Peu nuageux | ✅ |
| Mar a-m | [0,0,0,0,0,0] | ☀️ Ensoleillé | ☀️ Ensoleillé | ✅ |

Les correctifs (unité % + agrégation représentative) éliminent les biais « trop
couvert » et « ⛅ partout ». L'orage Vigilance tombe pile (a-m + soir = MF).

**Vigilance rouge** : `VIGIL-DIAG dept 35 | max=Rouge | émission=2026-06-22T04:01Z |
Orages:Jaune, Canicule:Rouge`. La rouge a été **émise à 04:01 UTC** → captée par le
run de 04:40 UTC (sujet « Vigilance rouge : Canicule »). Le mail de la veille
après-midi (fetch 16:40 UTC) la précédait légitimement. Pas de trou : timing confirmé.

### 2026-06-21 (après-midi/soir) — correctifs validés ; écarts = doctrine/modèle

1er mail avec **tous** les correctifs (unité % + agrégation représentative).

| Tranche | codes | nébul moy/max | Nous | MF.com | Verdict |
|---|---|---|---|---|---|
| Dim soir | [1,2,0,2,2,2] | 60/100 | ⛅ Partiel. | ☁️ Couvert | seuil ? (1 pt) |
| Lun nuit | [2,2,0,0,0,0] | 28/100 | 🌤️ Peu nuageux | 🌤️ Peu nuageux | ✅ |
| Lun matin | [0,0,2,0,0,2] | 26/99 | 🌤️ Peu nuageux | 🌤️ Peu nuageux | ✅ |
| Lun a-m | [0,0,0,95,95,95] | 28/100 · 0 mm | ⛈️ Orage | 🌧️ Averse | doctrine |
| Lun soir | [95,95,95,95,2,2] | — | ⛈️ Orage | ⛈️ Orage | ✅ |

- **Raffinage validé** : Lun nuit/matin collent à MF (peu nuageux), plus de « ⛅ partout ».
- **Orage = Vigilance** (overlay 95) : fenêtre plus large que MF (a-m + soir vs averse + orage). Doctrine assumée ; soir ✅. À arbitrer si on veut resserrer sur MF.
- **Pluie Lun a-m** : AROME 0 mm vs averse MF → divergence de **modèle**, pas un seuil.
- **Dim soir** : nous partiel (60 %), MF couvert → **seuil** partiel/couvert à surveiller (1 seul point, pas d'ajustement).

### 2026-06-21 (matin) — 1ᵉʳ mail avec les 2 correctifs ; raffinage agrégation

`PICTO-DIAG` enfin en vraies fractions (ex. dim. matin tot moy/max **19/93 %**). Le
fix d'unité a **supprimé les « couvert » abusifs** ✅. Mais l'agrégation « mixte → 2 »
était trop brutale → on affichait **« partiellement nuageux » (⛅) partout**, 1 cran
au-dessus de MF (peu nuageux/ensoleillé sur des matinées à 20-33 % de nuages).

| Tranche | codes | nébul moy/max | Avant (mixte→2) | MF.com |
|---|---|---|---|---|
| Dim matin | [0,0,0,0,2,1] | 19/93 | ⛅ Partiel. | 🌤️ Peu nuageux |
| Dim a-m | [2,2,0,0,1,2] | 46/89 | ⛅ Partiel. | 🌤️ Peu nuageux |
| Lun matin | [0,0,2,2,0,0] | 33/99 | ⛅ Partiel. | ☀️ Ensoleillé |

**Raffinage** : ciel sec = niveau **représentatif (moyen)** au lieu de « mixte→2 »,
+ garde-fou éclaircies (jamais couvert plein s'il reste du soleil). Résultat attendu :
dim matin/a-m → **peu nuageux** (colle à MF), tout en gardant « 1 soleil + 5 couvert →
éclaircies ». À vérifier au prochain mail.

### 2026-06-20 (après-midi) — BUG D'UNITÉ trouvé via PICTO-DIAG

Le log `PICTO-DIAG` du run de l'après-midi montrait des nébulosités brutes de
**35, 99, 16…** (échelle 0-100) — or une fraction ≤ 1. **AROME sert la nébulosité
en % (0-100)**, mais la source la traitait en **fraction** (« frac » = identité),
puis le moteur picto ×100 → **35 % → 3500 → « couvert »**. C'est **la** cause du
biais « trop couvert ».

Contre-preuve décisive : ARPEGE tire **le même coverage** `TOTAL_CLOUD_COVER` du
**même WCS** et le déclare déjà `pct_frac` (÷100). Cause probable : héritage d'une
source antérieure (Open-Meteo → webservice → API) jamais revérifié à la bascule
ADR-0021 ; le fixture synthétique (0,5 → 0,5) ne pouvait pas l'attraper.

**Correctif** : `cloud_cover` total/bas/moyen passés en `pct_frac` (÷100) dans
`meteofrance_arome.py` ; fixture + test de régression inversés ; le ÷100 rend les
codes corrects (35 % → peu nuageux). À **vérifier au prochain mail** : les pictos
devraient coller bien mieux à MF.com (moins de « couvert » sur ciel partiel).


### 2026-06-20 — Pleine-Fougères (mail matin, run AROME ~02 Z ; MF.com relevé ~08 h)

| Tranche | MF.com | Mail | Notre code | Écart |
|---|---|---|---|---|
| Sam. 20 matin | Peu nuageux · 22° | Couvert ☁️ · 15/21° | `Cloud` (>86 %) | **trop couvert (+1-2)** |
| Sam. 20 après-midi | Peu nuageux · 25° | Couvert ☁️ · 22/24° | `Cloud` (>86 %) | **trop couvert (+1-2)** |
| Sam. 20 soir | Dégagé · 21° | Peu nuageux ⛅ · 22/24° | `PartlyCloud` (38-86 %) | léger |
| Dim. 21 matin | Peu nuageux · 25° | Peu nuageux 🌤️ · 18/26° | `LightCloud`/`PartlyCloud` | ✓ |
| Dim. 21 après-midi | Peu nuageux · 31° | Peu nuageux ⛅ · 28/32° | `PartlyCloud` | ✓ |
| Dim. 21 soir | (n/d) | Ensoleillé ☀️ · 26/32° | `Sun` | — |

Notes : samedi décroche (couvert) mais pas dimanche → la réduction cirrus ne s'est
pas déclenchée samedi (couches basse/moyenne non dégagées). Pas pluie partout (0 %).
Manque : cloud_cover horaire (total/bas/moyen) par tranche pour trancher agrégation
vs réalité AROME → **instrumenter avant de toucher aux seuils**.
