# Présentation

- `AirRoute-BI.pptx` : les diapositives. Le texte à dire est aussi dans les notes de chaque diapositive.
- `AirRoute-BI.pdf` : une copie de secours.
- `QUESTIONS.md` : les questions possibles du professeur, avec les réponses.

## Partage

| Qui | Diapositives | Démonstration | Temps |
|---|---|---|---|
| **Mourad** | 1 à 5 | Vue d'ensemble | environ 2 min 30, puis 1 min de démo |
| **Assil** | 6 à 10 | Itinéraire | environ 2 min 30, puis 1 min de démo |
| **Mouhaned** | 11 à 15 | Analyse croisée | environ 2 min 30, puis 1 min de démo |

Chacun a cinq diapositives et presque le même nombre de mots. Parlez lentement. Ne lisez pas : dites la même idée avec vos mots.

## Mourad

**1. Page de titre**

Bonjour. Nous sommes Mourad, Assil et Mouhaned. Notre projet s'appelle AirRoute BI. Nous étudions les vols dans le monde. Nous utilisons deux bases de données : MongoDB et Neo4j. Chacune répond aux questions qu'elle sait bien traiter.

**2. Cinq questions**

Nous sommes partis de cinq questions. Quand il faut compter, par exemple les retards, nous utilisons MongoDB. Quand il faut suivre des liens, par exemple un trajet, nous utilisons Neo4j. La dernière question a besoin des deux bases : les grands aéroports sont-ils plus souvent en retard ?

**3. Les données**

Nous avons deux sources. OpenFlights donne les aéroports et les routes du monde. BTS donne les vrais vols américains, avec leurs retards. Nous avons pris le même mois pour les deux : juin 2014. Le code de l'aéroport, comme TUN pour Tunis, relie les deux sources.

**4. L'architecture**

D'abord, nous nettoyons les données. Ensuite, nous les chargeons dans les deux bases. La flèche orange est importante : Neo4j calcule l'importance de chaque aéroport, puis envoie le résultat à MongoDB. À la fin, un tableau de bord affiche tout. Une seule commande lance le travail.

**5. Le modèle MongoDB**

Dans MongoDB, une route est un document. La liste des avions est dans le document, car nous la lisons toujours avec la route. La compagnie est dans une autre collection, car beaucoup de routes la partagent. Pour les relier, nous utilisons lookup. Je laisse la parole à Assil.

## Assil

**6. Les retards**

Merci Mourad. Un vol sur quatre arrive avec au moins 15 minutes de retard. American Eagle a le plus de retards : 33 %. Hawaiian en a le moins : 4,5 %. Mais attention, Hawaiian fait surtout des vols courts entre des îles. La comparaison n'est donc pas parfaite.

**7. Les index**

Nous cherchons les 84 routes qui partent de Tunis. Sans index, MongoDB lit toutes les routes : plus de 66 000. Avec un index, il en lit seulement 84. Et si l'index contient déjà toute la réponse, il ne lit aucun document. L'index prend un peu de place et ralentit un peu les écritures.

**8. Au-delà du cours**

Nous avons ajouté quatre choses. Un : MongoDB refuse les documents mal faits. Deux : nous calculons une moyenne sur sept jours. Trois : nous trouvons les aéroports proches de Tunis. Quatre : nous partageons les routes entre deux serveurs, c'est le sharding. C'est une démonstration sur un seul ordinateur.

**9. Le modèle Neo4j**

Passons à Neo4j. Ici, les données forment un graphe. Les aéroports, les compagnies et les routes sont des nœuds. Les flèches sont des relations. La flèche orange, AR_DIRECT, dit qu'il existe un vol direct entre deux aéroports. Elle contient aussi la distance en kilomètres.

**10. Tunis – Le Cap**

Comment aller de Tunis au Cap ? Avec le moins de vols, il faut deux vols, en passant par Amsterdam. Avec le moins de kilomètres, il faut quatre vols, en passant par l'Afrique. On gagne 2 784 kilomètres, mais on change plus souvent d'avion. Je laisse la parole à Mouhaned.

## Mouhaned

**11. Les aéroports importants**

Merci Assil. Quels aéroports servent le plus de passage entre les autres ? Paris est premier. La surprise est Anchorage, en Alaska : il est quatrième avec seulement 34 destinations. Pourquoi ? Parce qu'il relie l'Alaska au reste du monde. Avoir beaucoup de destinations ne suffit donc pas.

**12. La question principale**

Voici notre question principale. Les aéroports importants sont un peu plus souvent en retard, mais le lien est faible : 0,21. Par contre, ils annulent moins de vols : moins 0,50. Attention, cela montre un lien, pas une cause. Et nous avons seulement un mois et un pays.

**13. Si des aéroports ferment**

Que se passe-t-il si des aéroports ferment ? Si nous en fermons 100 au hasard, 95 % des aéroports restent reliés. Si nous fermons les 100 plus importants, il en reste 71 %. Le réseau résiste donc bien aux pannes au hasard, mais il dépend beaucoup des grands aéroports.

**14. Comparer les temps**

Nous avons posé la même question aux deux bases : où peut-on aller depuis Tunis ? Pour un vol, les temps sont presque les mêmes. Pour trois vols, Neo4j met 9 millisecondes et MongoDB au moins 90. Neo4j est plus rapide ici, car il suit des liens déjà enregistrés.

**15. Conclusion**

Pour finir : MongoDB est très bien pour compter, et Neo4j pour suivre des liens. Ensemble, ils répondent à plus de questions. Notre projet a des limites : un seul mois, et des retards seulement aux États-Unis. Nous passons maintenant à la démonstration. Merci pour votre attention.

## Démonstration (3 minutes)

**1. Mourad** : Ouvrir le dashboard, vue **Vue d'ensemble**. Montrer les chiffres du réseau.

> « Voici notre tableau de bord. Il lit les deux bases en direct. Ici, nous voyons le nombre d'aéroports, de compagnies et de routes. »

**2. Assil** : Vue **Itinéraire**, de `TUN` à `CPT`. Montrer les deux trajets.

> « Je choisis Tunis et Le Cap. Le premier trajet a moins de vols. Le deuxième a moins de kilomètres. »

**3. Mouhaned** : Vue **Analyse croisée**. Montrer le graphique.

> « Ici, nous utilisons les deux bases ensemble. Chaque point est un aéroport américain. Plus il est à droite, plus il est important. Plus il est haut, plus il a de retards. Le lien existe, mais il est faible. »

## Avant de commencer

1. Ouvrir Docker Desktop et attendre qu'il soit prêt.
2. Dans le dossier du projet, lancer :
   ```powershell
   docker compose up -d
   .\.venv\Scripts\python -m streamlit run dashboard/app.py
   ```
3. Attendre une minute, puis ouvrir les trois vues de la démonstration une fois.
4. Ouvrir `AirRoute-BI.pptx`.

Ne jamais lancer `docker compose down -v` : cela efface les données.
