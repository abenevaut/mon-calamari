# The Force

> "*The Force [...] It's an energy field created by all living things. It surrounds us and penetrates us; it binds the galaxy together.*"
>
> ―Obi-Wan Kenobi

ISO Debian 13 « trixie » (amd64) live et installable, orientée serveur
---
Emacs, Openbox, pilotes NVIDIA, Docker rootless avec GPU, sbx, accès distant SSH et pare-feu iptables.

## Paquets principaux

- **emacs** — complet, en console et en graphique (GTK) ; **zsh**,
  **keepassxc** (gestionnaire de mots de passe)
- **docker** — `docker.io` en mode **rootless** : un daemon par utilisateur,
  cloisonné des autres comptes ; GPU NVIDIA accessible aux conteneurs
  (`nvidia-container-toolkit`)
- **sbx** — CLI Docker Sandboxes ; mise à jour par `sudo docker-sandbox-update`
- **nvidia** — pilotes propriétaires (`nvidia-driver`, `nvidia-smi`), module
  noyau compilé par DKMS ; `nvidia-container-toolkit` via le dépôt apt
  officiel NVIDIA (absent de Debian)
- **openbox** + lightdm — interface graphique minimale (pas de bureau complet)
- **openssh-server**, **iptables**, **snmpd**, **calamares** (installateur)

## Utiliser l'ISO

1. Copier l'ISO sur une clé USB (image hybride) et démarrer le PC dessus :
   64 bits (amd64), BIOS ou UEFI, ~2 Gio de RAM. 32 bits et ARM non pris en
   charge.
2. Le **live** ouvre automatiquement une session Openbox en français
   (utilisateur `celia`, machine `kids-pc`, sans mot de passe).
3. Pour installer sur le disque : menu Openbox (clic droit) → « Installer The
   Force ». Calamares demande le login et le mot de passe ; aucune connexion
   automatique sur le système installé.
4. Accès distant : ssh par mot de passe (`PermitRootLogin no`). Sur le live,
   `celia` n'a pas de mot de passe : `sudo passwd celia` avant de se connecter.
5. Tester sans risque dans une machine virtuelle :

```bash
./run-qemu.sh --uefi --install   # live + disque 20 Go pour tester l'installation
./run-qemu.sh --uefi --installed # démarre le système installé
```

## Configurations personnalisées

| Sujet | Réglage |
|---|---|
| **NTP** | `systemd-timesyncd` : serveur `ntp.univ-angers.fr`, pool NTP français (`fr.pool.ntp.org`) en repli (`etc/systemd/timesyncd.conf.d/99-ntp.conf`) |
| **Sources APT** | miroir Debian de l'université de Pau (`ftp.univ-pau.fr`), `security.debian.org` pour les mises à jour de sécurité (`config/bootstrap`) ; dépôt apt officiel NVIDIA pour `nvidia-container-toolkit` (`config/archives/`), conservé sur le système installé ; clé GPG NVIDIA téléchargée au build et vérifiée par empreinte épinglée (`auto/config`), jamais stockée dans le dépôt |
| **Docker** | daemon rootless **par compte utilisateur** (unité systemd et `daemon.json` livrés par `/etc/skel`), démarre au boot sans session ouverte (linger), runtime `nvidia` par défaut |
| **sbx** | CLI installée au build depuis les releases GitHub de `docker/sbx-releases` ; `sudo docker-sandbox-update` retélécharge la dernière version |
| **SNMP** | à l'installation, un dialogue Calamares propose d'envoyer les logs vers `192.168.1.4` (port standard 162) ou de désactiver l'envoi (pc portable) ; le service `snmp-log-forward` transmet tout le journal système (logs des services), en plus des événements natifs de `snmpd` ; snmpd n'écoute qu'en local |
| **Pare-feu / SSH** | iptables : entrée DROP par défaut, ssh (tcp/22) seul port ouvert, limité à 3 nouvelles connexions/minute ; authentification par mot de passe assumée, root interdit |
| **Durcissement** | inspiré du référentiel ANSSI BP-028 appliqué par [securix](https://github.com/cloud-gouv/securix) : ligne noyau durcie (spectre_v2, L1TF, MDS, slub_debug — SMT conservé), sysctl (sysrq off, panic sur oops), audit des exécutions de commandes + rotation auditd, politique de mots de passe, clés d'hôte SSH absentes de l'ISO (régénérées au premier boot), mises à jour de sécurité automatiques (`unattended-upgrades`) |
| **Installation** | module Calamares `postinstall` : IP statique + DNS, confirmation de l'envoi des logs au serveur SNMP, montage SMB demandé interactivement, linger + cron pour l'utilisateur créé, aucune clé SSH générée |

## Construire l'ISO

`live-build` est un outil **Debian** : la construction se fait sur
Debian/Ubuntu, ou dans un conteneur/VM Debian depuis un autre hôte
(openSUSE, Fedora, Arch...). Le build réclame les droits root et une connexion
internet ; il produit `theForce-amd64.hybrid.iso`.

### Sur Debian/Ubuntu

```bash
sudo apt install live-build debootstrap wget gnupg ca-certificates
./clean.sh      # optionnel : repartir de zéro — supprime AUSSI l'ISO produite
./build.sh      # produit theForce-amd64.hybrid.iso, journal dans build.log
./run-qemu.sh --uefi   # tester
```

### Depuis un hôte non-Debian — conteneur Debian

```bash
sudo podman run --rm -it --privileged -v "$PWD":/work -w /work debian:trixie bash
# --- dans le conteneur ---
apt update && apt install -y live-build debootstrap wget gnupg ca-certificates
./clean.sh && ./build.sh
```

L'ISO apparaît directement sur l'hôte (dossier monté) ; après un build rootful
elle appartient à root : `sudo chown $USER theForce-amd64.hybrid.iso`.

### Intégration continue

À chaque push sur `main` (ou lancement manuel), l'action GitHub
`.github/workflows/build-iso.yml` construit l'ISO — dans un conteneur Debian
trixie privilégié sur le runner, car le live-build d'Ubuntu est trop ancien
pour les options du projet — et l'attache au run : téléchargeable depuis
l'onglet **Actions** (artefact `theForce-amd64-hybrid-iso`, avec sa somme
SHA-256) ; le journal de build est attaché en cas d'échec.
