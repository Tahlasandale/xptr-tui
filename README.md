# xptr-tui

Application TUI ultra-légère (Python 3 stdlib + `curses`, zéro dépendance) pour configurer indépendamment chaque périphérique de pointage (`libinput` / `xinput`) sous Xorg (`dwm`, `i3`, etc.) avec **application en direct** et **auto-enregistrement persistant**.

## Aperçu

| Interface principale (périphériques & propriétés `libinput`) | Aperçu export `xorg.conf.d` (`x`) |
| :---: | :---: |
| ![Interface principale xptr-tui](docs/screenshots/main.png) | ![Export Xorg xptr-tui](docs/screenshots/xorg-export.png) |

## Utilisation

```bash
# Ouvrir l'interface TUI
xptr-tui

# Appliquer les réglages sauvegardés au démarrage de session (silencieux)
xptr-tui --apply

# Lister les périphériques détectés
xptr-tui --list

# Exporter la configuration au format /etc/X11/xorg.conf.d/
xptr-tui --export-xorg
```

## Raccourcis clavier

| Touche | Action |
| :--- | :--- |
| `↑` / `↓` ou `k` / `j` | Naviguer dans les périphériques ou les propriétés |
| `Tab` | Basculer entre le panneau Périphériques et Propriétés |
| `←` / `→` ou `h` / `l` | Ajuster une valeur / cycler une option |
| `[` / `]` | Pas fin sur les valeurs numériques |
| `Space` / `Enter` | Basculer un booléen / cycler un choix |
| `r` | Réinitialiser le périphérique sélectionné aux valeurs par défaut |
| `R` | Recharger les périphériques branchés |
| `x` | Aperçu de l'export `xorg.conf.d` |
| `q` | Quitter |

## Persistance

- Chaque modification applique `xinput set-prop` immédiatement et enregistre atomiquement dans `~/.config/xptr-tui/config.json`.
- `xptr-tui --apply &` dans `~/.xinitrc` restaure automatiquement tous les réglages au démarrage de la session X11.

## Tests

```bash
python3 -m unittest discover -s tests -v
```
