<div align="center">

<img src="favicon.png" alt="Logo SX" width="96" />

# Supercross · Compte à rebours

**Une page, un coup d'œil : à quelle heure démarre la prochaine course chez toi, et qui mène le championnat.**

🇬🇧 [Read in English](README.md)

![HTML](https://img.shields.io/badge/HTML%20%2F%20CSS%20%2F%20JS-vanilla-ff2d1f?style=flat-square)
![Python](https://img.shields.io/badge/Python-3-12151a?style=flat-square&logo=python&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/mise%20%C3%A0%20jour-automatique-12151a?style=flat-square&logo=githubactions&logoColor=white)
![Langues](https://img.shields.io/badge/langues-7-ff2d1f?style=flat-square)

</div>

---

## 🏁 C'est quoi ?

Une page web qui suit **Supercross, Pro Motocross et SMX World Championship** à ta place.

Plus besoin de fouiller le site officiel ni de convertir les fuseaux horaires de tête : tu ouvres la page, et tu sais tout de suite **quand la prochaine course démarre** et **qui est en tête du championnat**.

Elle se met à jour **toute seule**. Personne n'a à intervenir entre deux courses.

## ✨ Ce qu'elle fait

### ⏱️ Un compte à rebours jusqu'au prochain départ
Jours, heures, minutes, secondes, jusqu'au départ des courses. Au-dessus : le nom de la manche, la date, la ville et le stade, avec des badges quand c'est utile (**250SX West**, **250SX East**, **Triple Crown**).

### 🌍 Ton heure et l'heure du stade, côte à côte
L'heure de départ est affichée **dans le fuseau de ton appareil** et **dans celui du stade**, avec l'heure actuelle des deux.

### 📅 Le fil de la saison
Une barre de progression montre où en est le championnat (manche 5 sur 17, par exemple), et les **3 prochaines manches** s'affichent juste en dessous.

### 🏆 Les classements du top 5
Un carrousel défile entre les championnats (Supercross, Pro Motocross, SMX) et présente les **5 premiers pilotes de chaque classe** : 450SX, 250SX West / East, 450MX, 250MX, 450SMX, 250SMX.
Pour chaque pilote : numéro, position, points et **drapeau de son pays**.

### 🎨 Une ambiance qui change
La lueur en arrière-plan prend **les couleurs de la marque** des pilotes affichés. Les animations sont légères et s'adaptent si ton appareil limite les animations.

### 🗣️ Dans ta langue
La page s'affiche automatiquement en **français, anglais, espagnol, allemand, italien, portugais ou néerlandais**, selon ton appareil.

> 💡 Pour tester : ajoute `?lang=en` ou `?tz=Asia/Tokyo` à l'adresse de la page.

## ⚙️ Comment elle reste à jour

Tout vient du **site officiel supermotocross.com**. Rien n'est écrit à la main.

```
supermotocross.com ─► robot Python (GitHub Actions, toutes les heures) ─► schedule.json + standings.json ─► la page
```

| Quoi | Quand |
| --- | --- |
| **Le calendrier** | relu **à chaque passage du robot**. Si une date, une heure ou un lieu change, la page suit. |
| **Les classements** | lus **quelques heures après une course**, puis chaque heure jusqu'à ce que les points aient bougé. |
| **Les drapeaux** | récupérés une seule fois, à l'apparition d'un nouveau pilote. |

Si le site officiel change de présentation, le robot **ne casse rien** : il garde les dernières bonnes données.

## 🧱 Ce qu'il y a dedans

| Fichier | Rôle |
| --- | --- |
| `index.html` | La structure de la page |
| `style.css` | Tout le style |
| `script.js` | La logique : compte à rebours, fuseaux, carrousel, langues |
| `schedule.json` | Le calendrier officiel, généré par le robot |
| `standings.json` | Les classements et les drapeaux, générés par le robot |
| `scripts/update_standings.py` | Le robot qui lit le site officiel (aucune dépendance) |
| `.github/workflows/standings.yml` | La planification GitHub Actions |
| `favicon.png` | L'icône de la page |

## 🔒 Vie privée

La fréquentation est mesurée avec [GoatCounter](https://www.goatcounter.com) : **sans cookies**, donc **sans bannière de consentement**.

## ⚠️ À savoir

Projet de fan, **non officiel**, sans lien avec Feld Entertainment, la AMA ni SuperMotocross. Les données viennent de [supermotocross.com](https://www.supermotocross.com).

---

<div align="center">

Fait avec ❤️ et beaucoup de poussière de piste · Réalisé avec l'aide de [Claude](https://claude.ai)

</div>
