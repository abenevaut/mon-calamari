# The Force

> "*The Force [...] It's an energy field created by all living things. It surrounds us and penetrates us; it binds the galaxy together.*"
>
> ―Obi-Wan Kenobi, to Luke Skywalker

Système GNU/Linux minimaliste basé sur Debian 13 « trixie », orienté serveur :
gestionnaire de fenêtres Openbox, Emacs, pilotes NVIDIA, Docker en rootless avec
accès GPU, Docker Sandboxes (sbx),
acces distant par mot de passe et pare-feu iptables. Les paquets proviennent du
miroir Debian de l'université de Pau (`ftp.univ-pau.fr`, voir `config/bootstrap`).

Télécharger [ici](https://github.com/ElenaFri/debian-minimal-kids/releases/latest)
(ISO ~1,46 Gio, vérifiable avec `SHA256SUMS.txt`)

![Bureau par défaut](screenshots/default_desktop.png)

Applications : Emacs (complet — console et GTK), zsh ; en graphique
uniquement le gestionnaire de fenêtres Openbox et KeePassXC
(gestionnaire de mots de passe).

## Compatibilité

- PC 64 bits (amd64), BIOS ou UEFI avec Secure Boot ; ~2 Gio de RAM.
- Démarrage clé USB (image hybride) ou DVD. Essayer le mode live avant
  d'installer ; installation permanente via l'icône « Installer The Force » (Calamares).
- Non pris en charge : 32 bits, ARM (Raspberry Pi, Mac Apple Silicon) ; le
  matériel très récent et les anciennes puces WiFi Broadcom (b43) peuvent
  manquer de pilote.
- Test sans risque : machine virtuelle (voir `run-qemu.sh`).

## Construire

`live-build` est un outil **Debian** : la construction se fait sur Debian/Ubuntu/
LMDE, ou dans un conteneur/VM Debian si l'hôte est d'une autre famille (openSUSE,
Fedora, Arch...).

### Sur Debian/Ubuntu

```bash
sudo apt install live-build debootstrap
./clean.sh          # (optionnel) repartir de zéro ; à lancer AVANT le build
./build.sh          
./run-qemu.sh --uefi # tester (voir « Tester dans QEMU »)
```

### Depuis un hôte non-Debian (openSUSE, Fedora...) — conteneur Debian

Le build réclame les droits root et le montage de pseudo-systèmes de fichiers,
d'où `--privileged`. Le dossier du projet est monté dans le conteneur, donc
l'ISO produite apparaît directement sur l'hôte.

```bash
# openSUSE : sudo zypper install podman    (ou docker)
# Rootful (sudo podman) recommandé : lb build monte proc/sys et des loop devices.
sudo podman run --rm -it --privileged -v "$PWD":/work -w /work debian:trixie bash
# --- dans le conteneur ---
apt update && apt install -y live-build debootstrap
./clean.sh && ./build.sh
exit
```

L'ISO produite appartient à root (build rootful) : au besoin,
`sudo chown $USER theForce-amd64.hybrid.iso`. Puis, de retour sur
l'hôte, tester avec QEMU (`./run-qemu.sh --uefi`). Ne pas lancer `./clean.sh`
entre le build et le test : `lb clean` supprime les artefacts, **ISO comprise**.

Résultat : `theForce-amd64.hybrid.iso`. Au démarrage du **live**, Openbox
s'ouvre en session automatique (`celia` sur `kids-pc`, autologin posé par
live-config), en français. Sur le **système installé** (focus serveur), il n'y a
PAS de connexion automatique (voir `users.conf`) : lightdm affiche son écran
de connexion et Openbox ne démarre qu'après une connexion manuelle.

## Tester dans QEMU

Le son n'est pas émulé par défaut ; le script ajoute une carte Intel HDA reliée
à l'audio de l'hôte :

```bash
./run-qemu.sh              # live avec le son (amorçage BIOS / isolinux)
./run-qemu.sh --uefi       # amorçage UEFI (menu GRUB)
./run-qemu.sh --uefi --install     # + disque de 20 Go pour tester l'installation
./run-qemu.sh --uefi --installed   # démarre ensuite le système installé (sans CD)
```

**Tester le système installé :** installer avec `--uefi --install`, puis
fermer la VM une fois Calamares terminé et lancer `--uefi --installed`. En UEFI,
l'installateur enregistre l'entrée de démarrage dans la mémoire NVRAM du
firmware ; le script la garde dans `kids-test-ovmf-vars.fd` (réinitialisée à
chaque nouvelle `--install`). Sans elle, OVMF ne sait pas amorcer le disque et
GRUB tombe sur son invite de commande (`grub>`). Utiliser les mêmes options
(`--uefi` ou non) pour l'installation et pour le démarrage.

Par défaut QEMU amorce en BIOS (menu isolinux). Pour voir le menu **GRUB**,
il faut amorcer en UEFI : `--uefi` branche le firmware OVMF et copie
les variables NVRAM dans un fichier jetable `kids-ovmf-vars.fd`. Installer OVMF
selon la distribution :

```bash
sudo apt install qemu-system-x86 ovmf        # Debian/Ubuntu
sudo zypper install qemu-x86 qemu-ovmf-x86_64 # openSUSE
sudo dnf install qemu-system-x86 edk2-ovmf    # Fedora
```

Commande équivalente, sur une seule ligne :

```bash
qemu-system-x86_64 -enable-kvm -m 2048 -smp 2 -cdrom theForce-amd64.hybrid.iso -boot d -audiodev pipewire,id=snd0 -device ich9-intel-hda -device hda-duplex,audiodev=snd0
```

### Le son dans QEMU (openSUSE : paquet à installer)

Sur certaines distributions, les backends audio de QEMU sont des **paquets
séparés**. Sans eux, la liste donnée par `qemu-system-x86_64 -audiodev help` se
réduit à `none`, `spice` et `wav`, et **QEMU plante (erreur de segmentation)**
des qu'on lui demande `-audiodev pipewire` ou `pa`, sans message explicite.

```bash
sudo zypper install qemu-audio-pipewire   # openSUSE, session PipeWire
sudo zypper install qemu-audio-pa         # openSUSE, session PulseAudio
sudo apt install qemu-system-x86          # Debian/Ubuntu : backends inclus
```

`run-qemu.sh` lit cette liste et choisit lui-même `pipewire`, puis `pa` en
repli. S'il n'en trouve aucun, il avertit et démarre **sans son** au lieu de
planter.

### Dépannage

| Symptôme | Cause probable | Remède |
|---|---|---|
| `Erreur de segmentation` au lancement | Backend audio absent (voir ci-dessus) | Installer `qemu-audio-*`, ou `--no-audio` |
| Pas de son dans la VM | Aucun backend audio à l'installation de QEMU | Idem ; vérifier `qemu-system-x86_64 -audiodev help` |
| `Display 'sdl' is not available` | SDL non compilé dans QEMU | Utiliser `gtk` (défaut), ou `--display=vnc=:0` |
| `Firmware UEFI (OVMF) introuvable` | OVMF non installé | Voir plus haut |
| Très lent, avertissement `/dev/kvm inaccessible` | KVM indisponible | Activer la virtualisation (BIOS), ajouter l'utilisateur au groupe `kvm` ; sinon `--no-kvm` |

Options de dépannage de `run-qemu.sh`, combinables avec les autres :

```bash
./run-qemu.sh --uefi --no-audio          # sans carte son
./run-qemu.sh --uefi --display=vnc=:0    # sans fenêtre : client VNC sur localhost:5900
./run-qemu.sh --uefi --no-kvm            # émulation pure (lent)
```

## Openbox

Gestionnaire de fenêtres léger (focus serveur), en remplacement d'un bureau
complet. Toute la configuration vit dans `etc/skel/.config/openbox/` (via
`config/includes.chroot_after_packages/`), identique sur le live et le système
installé.

- Session : `openbox` est la seule session X disponible, donc la session par
  défaut de lightdm. **Live** : autologin de `celia` dans Openbox (posé par
  live-config au démarrage). **Système installé** : `doAutologin: false` dans
  `users.conf` — lightdm affiche son écran de connexion et Openbox ne
  s'ouvre qu'après une connexion manuelle (aucun lancement automatique au
  boot d'un PC).
- Menu (clic droit) : `menu.xml` minimal — xterm, « Installer The Force »
  (Calamares), quitter la session.
- `rc.xml` minimal (focus, placement).
- Thème GTK Yaru-magenta pour le greeter lightdm (seule interface graphique
  restante avec Openbox).
- Menus d'amorçage et splash Plymouth : thématiques par défaut de Debian
  (aucun thème ni image personnalisé embarqué).
- Correcteur orthographique français actif partout.
- Démarrage sans clignotement ni écran noir : `GRUB_GFXPAYLOAD_LINUX=keep`
  (installé) et `gfxpayload=keep` conservé dans le `config.cfg` du live — ce
  réglage transmet le framebuffer graphique de GRUB au noyau ; sans lui, GRUB
  repasse le firmware en mode TEXTE au chargement du noyau. Le hook
  `0560-grub-quiet-boot` passe `quiet_boot` à 1 dans `/etc/grub.d/10_linux`
  pour supprimer les messages « Loading Linux… » entre le menu GRUB et Plymouth.
  `etc/initramfs-tools/modules` force le chargement immédiat des pilotes
  d'affichage de VM (`bochs`/`virtio-gpu`/`qxl`/`vmwgfx`) ; sur matériel réel,
  udev charge le bon pilote (i915/amdgpu…) dès l'initramfs.
- Lanceur « Installer The Force » : également proposé dans le menu Openbox
  (`calamares-install-debian`) ; `usr/bin/add-calamares-desktop-icon` continue
  de poser le `.desktop` dans `~/Bureau` (sans effet visuel sous Openbox).

## NVIDIA

Pilotes propriétaires `nvidia-driver` (branche stable la plus récente de trixie,
section non-free) + `nvidia-smi`, avec `linux-headers-amd64`, `gcc` et `make` pour
la compilation DKMS du module noyau (`nvidia.list.chroot`).

## Docker (rootless) avec GPU NVIDIA

- Paquets : `docker.io`, `rootlesskit`, `nvidia-container-toolkit`, `uidmap`,
  `dbus-user-session`, `slirp4netns`, `pasta`, `apparmor` (`docker.list.chroot`).
- **Un daemon par utilisateur, cloisonné des autres comptes** : l'unité
  `~/.config/systemd/user/docker.service` (avec son lien
  `~/.config/systemd/user/default.target.wants/`), `~/.config/docker/daemon.json`
  et l'export `DOCKER_HOST=unix:///run/user/$(id -u)/docker.sock` (`~/.zshrc`)
  sont livrés par `/etc/skel` — donc posés pour **tout nouveau compte**
  (`useradd -m`), live ou installé. Chaque daemon tourne dans son propre
  espace de noms utilisateur avec sa plage subuid/subgid allouée par `useradd`
  (hook 0610 pour `celia` sur le live) ; le socket
  `/run/user/<uid>/docker.sock` n'est accessible qu'à son propriétaire. `sbx`
  (Docker Sandboxes) fonctionne de la même façon, par compte.
- Docker au boot **sans session ouverte** (linger) : `celia` (live, hook 0610)
  et l'utilisateur créé à l'installation (module `postinstall`) ; pour tout
  autre compte : `sudo loginctl enable-linger <utilisateur>`.
- GPU dans les conteneurs : runtime `nvidia` en `default-runtime` dans
  `~/.config/docker/daemon.json` (répliqué depuis `/etc/docker/daemon.json`)
  grâce à `nvidia-container-toolkit` : `docker run --gpus all ...` fonctionne
  tel quel, par compte.

## Docker Sandboxes (sbx)

La CLI officielle **Docker Sandboxes** (`sbx`) est installée dans l'image au
build (hook 0620). `sudo docker-sandbox-update` retélécharge le **dernier
binaire** depuis les releases GitHub de `docker/sbx-releases` (artefact
`DockerSandboxes-linux-amd64-*.deb`, vérification SHA256) et installe `sbx` dans
`/usr/local/bin`.

## Installation personnalisee (module Calamares « postinstall »)

Le processus d'installation depuis le live est personnalisable : un module
job Python maison, `postinstall` (`usr/lib/calamares/modules/postinstall/`),
s'execute pendant l'installation (enregistre dans `etc/calamares/settings.conf`,
apres le module `users`) et applique sur la cible les etapes suivantes,
parametrees dans `etc/calamares/modules/postinstall.conf` (cle = valeur, toute
cle vide desactive l'etape) :

- **IP statique + DNS** du systeme installe (`static_ip`, `static_prefix`,
  `static_gateway`, `dns_servers`) : profil NetworkManager
  `StaticLAN.nmconnection` dans la cible
- **Collecteur SNMP** (`snmp_trap_ip`, `snmp_community`) : `trap2sink` dans
  `/etc/snmp/snmpd.conf` de la cible, `snmpd` active — les traps (logs) partent
  vers cette adresse (communaute configurable, defaut : public) ; snmpd
  n'ecoute que sur localhost, seuls les traps sortent
- **Serveur SMB, saisi interactivement** : un formulaire zenity demande
  serveur, partage, utilisateur, mot de passe, plus une **case a cocher
  « monter automatiquement le partage au demarrage »**. Rien n'est stocke
  en clair sur l'ISO ; les cles `smb_*` de la conf ne sont qu'un repli.
  Si la case est cochee : `//serveur/partage` monte au boot via `/etc/fstab`
  + `/etc/smbcredentials` (0600) dans la cible.
- **Linger systemd + cron** : l'utilisateur cree par le module `users` obtient
  le linger (`/var/lib/systemd/linger/<user>`) — son daemon Docker rootless
  demarre au boot, comme `celia` sur le live — et remplace `celia` dans
  `/etc/cron.allow` (0600)
- **Aucune clef SSH generee** : ni pour root ni pour l'utilisateur ; chacun
  cree sa clef lui-meme (`ssh-keygen`)

Le **choix login/mot de passe du nouvel utilisateur** et le **mot de passe
root** sont demandes par le module Calamares `users` classique
(`etc/calamares/modules/users.conf`).

## Durcissement (inspire de cloud-gouv/securix / referentiel ANSSI BP-028)

La configuration s'inspire du depot [cloud-gouv/securix](https://github.com/cloud-gouv/securix),
qui applique les recommandations ANSSI de durcissement des systemes GNU/Linux.

- **Sysctl noyau/reseau** (`etc/sysctl.d/98-hardening.conf`) : kptr_restrict,
  dmesg_restrict, Yama ptrace_scope=2, BPF non privilegie desactive, JIT durci,
  rp_filter, redirects ICMP desactives, syncookies, protected_hardlinks/symlinks.
- **Ligne de commande noyau** (ANSSI R8, dans `auto/config` et `config/binary`) :
  `pti=on slab_nomerge init_on_alloc=1 init_on_free=1 page_alloc.shuffle=1`.
- **Acces distant durci** (`etc/ssh/sshd_config.d/20-hardening.conf`) : le mode
  mot de passe reste actif, mais avec `MaxAuthTries 3`, `LoginGraceTime 30`,
  `PermitRootLogin no`, pas de forwarding X11/agent/TCP, `ClientAliveInterval
  300`, banner `/etc/issue.net` ; limitation de debit dans les regles iptables
  (3 nouvelles connexions tcp/22/minute max).
- **Mots de passe** : `libpam-pwquality` + `etc/security/pwquality.conf`
  (minlen 12, 3 classes, dictionnaire refuse).
- **Audit** : `auditd` + regles de base (`etc/audit/rules.d/99-hardening.rules`) :
  fichiers d'identites, sudoers, changement d'heure, chargement de modules,
  connexions.
- **Journal persistant** : `etc/systemd/journald.conf.d/99-persistent.conf`.
- **Services masques** (hook 0630) : bluetooth, avahi, cups, ctrl-alt-del ;
  `apparmor` active ; `unattended-upgrades` pour les mises a jour de securite
  (`etc/apt/apt.conf.d/20auto-upgrades` : telechargement + installation
  quotidiens des mises a jour de securite).
- **Cles d'hote SSH uniques** : aucune cle d'hote dans l'ISO — le hook 0630
  supprime celles que le postinst d'openssh-server genere au build. L'unite
  `ssh-hostkeys.service` les regenere au premier demarrage (a chaque session
  sur le live, une seule fois sur le systeme installe) : un serveur installe
  ne partage jamais ses cles avec l'ISO publique (risque d'usurpation/MITM).
- **Heure NTP** : `systemd-timesyncd` installe et active au boot — horodatage
  coherent des journaux d'audit, certificats TLS valides. Serveur par defaut :
  `ntp.univ-angers.fr` (`etc/systemd/timesyncd.conf.d/99-ntp.conf`), avec le
  pool Debian en repli si le serveur est injoignable.
- **Divers** : `umask 027` (`etc/profile.d/99-umask.sh`), pas de core dumps et
  maxlogins bornes (`etc/security/limits.d/99-hardening.conf`), cron restreint
  a root/celia (`etc/cron.allow`), bannières legales `/etc/issue{,.net}`.

## Pare-feu et ssh

- `iptables` + `iptables-persistent` : règles dans `/etc/iptables/rules.v4` et
  `rules.v6`, chargées au démarrage par `netfilter-persistent.service` (hook 0600).
  Entrée fermée par défaut (DROP) sauf loopback, connexions établies, **ssh
  (tcp/22)**, ICMP(v6) et DHCP.
- `openssh-server` avec **authentification par mot de passe**
  (`etc/ssh/sshd_config.d/10-password-auth.conf` : `PasswordAuthentication yes`,
  `PermitRootLogin no`), service `ssh.service` activé au boot. Sur le live, le
  compte `celia` n'a pas de mot de passe : `sudo passwd celia` pour pouvoir se
  connecter en ssh.

## Optimisations

- zram (zstd, 50 % RAM) + earlyoom, `vm.swappiness = 100` ; ModemManager et
  NM-wait-online masqués (hook 0510).
- Squashfs zstd niveau 22, menu GRUB UEFI à 3 s (hook 0520), `GRUB_TIMEOUT = 1`
  une fois installé.
- ISO allégée (hook 0540) : agent polkit léger (lxpolkit) sans la chaîne
  OpenCV/GDAL, PDF via qpdfview au lieu d'atril/yelp (pas de WebKitGTK),
  variantes de thèmes/curseurs et traductions superflues purgées, caches
  apt-file/xapian/plocate non construits.

## Structure du projet

| Chemin | Rôle |
|--------|------|
| `auto/config` | Options `lb config` figées |
| `config/package-lists/*.list.chroot` | Paquets : live, locale FR, bureau, applications, NVIDIA, Docker, sécurité (ssh/iptables), installateur Calamares |
| `config/includes.chroot_after_packages/etc/calamares/` | Branding The Force et réglages de l'installateur Calamares |
| `config/hooks/normal/0510-performance.hook.chroot` | zram, earlyoom ; services inutiles masqués |
| `config/hooks/normal/0600-services.hook.chroot` | Active ssh, ssh-hostkeys (cles uniques), systemd-timesyncd, netfilter-persistent ; liens des scripts rootless de docker.io |
| `config/hooks/normal/0610-docker-rootless.hook.chroot` | Linger + subuid/subgid pour `celia` (Docker rootless du live) |
| `config/hooks/normal/0620-docker-sandbox.hook.chroot` | Installe la CLI `sbx` (dernière release GitHub docker/sbx-releases) |
| `config/hooks/normal/0630-hardening.hook.chroot` | Durcissement : auditd/unattended-upgrades/apparmor activés, services masqués, **clés d'hôte SSH retirées de l'image** |
| `config/hooks/normal/0520-grub-timeout.binary` | Menu GRUB UEFI : délai de 3 s |
| `config/hooks/normal/0540-slim.hook.chroot` | Allège l'image (agent polkit léger, thèmes/curseurs et traductions superflus) |
| `config/includes.chroot_after_packages/` | Docker rootless (skel, daemon.json), sbx (`docker-sandbox-update`), iptables, ssh, skel Openbox |
| `config/includes.chroot_after_packages/etc/systemd/system/ssh-hostkeys.service` | Régénère les clés d'hôte SSH au premier démarrage (aucune clé dans l'ISO) |
| `config/includes.chroot_after_packages/etc/apt/apt.conf.d/20auto-upgrades` | Mises à jour de sécurité automatiques (quotidiennes) |
| `config/hooks/normal/0560-grub-quiet-boot.hook.chroot` | Supprime le flash « Loading Linux… » du GRUB installé |
| `config/includes.chroot_after_packages/etc/initramfs-tools/modules` | KMS précoce : démarrage net, sans changement de résolution |
| `config/hooks/normal/0525-grub-live-video.binary` | GRUB du live : gfxmode haute résolution, `gfxpayload=keep` conservé |
| `build.sh` / `clean.sh` / `run-qemu.sh` | Scripts pratiques (build, nettoyage, test QEMU avec son) |

## Réglages par défaut

| Paramètre | Valeur |
|-----------|--------|
| Langue / clavier | `fr_FR.UTF-8` / `fr` (AZERTY) |
| Shell utilisateur | `zsh` (`/usr/bin/zsh` ; live : hook `config/hooks/live/9000-user-shell-zsh.hook`, installé : `users.conf` + `/etc/default/useradd`) |
| Fuseau | `Europe/Paris` |
| Utilisateur / machine | `celia` / `kids-pc` |

Définis dans `auto/config`. Installation sur disque via Calamares (icône
« Installer The Force », proposé dans le menu Openbox du live) ; le système installé hérite du
français, du clavier AZERTY et du splash Plymouth.

## Inventaire : live vs système installé

Le système installé est un **clone du live** : Calamares copie le squashfs
(module `unpackfs`), purge les paquets propres au live (`packages`), puis
adapte la cible (`machineid`, `users`, `postinstall`, `bootloader`…). Les
différences :

| Élément | Live | Installé | Différence / note |
|---|---|---|---|
| Base Debian 13 trixie (amd64) : `bash`, `systemd-sysv`, `locales`, `console-setup`, `keyboard-configuration` | oui | oui | |
| Console : `emacs`, `zsh` | oui | oui | Emacs complet (console et GTK) |
| Coffre de mots de passe : `keepassxc` | oui | oui | |
| GUI minimale : `xorg`, `openbox`, `xterm`, `lightdm`, `lightdm-gtk-greeter`, `dbus-x11`, `xdg-user-dirs`, `x11-xserver-utils`, `yaru-theme-gtk`, `yaru-theme-icon` | oui | oui | pas de bureau lourd |
| Réseau : `network-manager` (dépendance de calamares-settings-debian), `wpasupplicant` | oui | oui | IP statique posée à l'installation (postinstall) |
| Firmwares : `firmware-linux-free`, `firmware-amd-graphics`, `firmware-intel-graphics`, `firmware-iwlwifi`, `firmware-realtek`, `firmware-atheros`, `firmware-mediatek`, `firmware-brcm80211`, `firmware-misc-nonfree`, `firmware-intel-sound`, `firmware-sof-signed`, `bluez-firmware` | oui | oui | |
| NVIDIA : `nvidia-driver`, `nvidia-smi`, `linux-headers-amd64`, `gcc`, `make` | oui | oui | module noyau DKMS compilé au boot |
| Docker rootless + GPU : `docker.io`, `rootlesskit`, `uidmap`, `dbus-user-session`, `slirp4netns`, `pasta`, `nvidia-container-toolkit` | oui | oui | daemon par compte utilisateur, jamais root |
| Docker Sandboxes : `sbx` (`/usr/local/bin`), `docker-sandbox-update`, `wget`, `ca-certificates` | oui | oui | MAJ par `docker-sandbox-update` ; fonctionne par compte |
| SSH : `openssh-server`, `openssh-client` | oui | oui | serveur activé au boot ; sur le live `celia` n'a pas de mot de passe (`sudo passwd celia`) |
| Pare-feu : `iptables`, `iptables-persistent` | oui | oui | règles chargées au boot |
| Sécurité : `auditd`, `libpam-pwquality`, `unattended-upgrades`, `apparmor`, `systemd-timesyncd` | oui | oui | services activés au boot |
| Supervision : `snmpd` | oui | oui | inactif sur le live ; activé à l'installation si `snmp_trap_ip` |
| SMB : `cifs-utils`, `smbclient` | oui | oui | montage fstab si la case est cochée |
| Amorceur : `grub2-common`, `grub-pc-bin`, `grub-efi-amd64-bin`, `efibootmgr` | oui | oui | installés sur le disque cible par Calamares |
| Démarrage / mémoire : `plymouth`, `zram-tools`, `earlyoom` | oui | oui | |
| Installateur : `calamares`, `calamares-settings-debian`, `zenity` | oui | **non** | purgés à l'installation (module `packages`) |
| Live : `live-boot`, `live-config`, `live-config-systemd` | oui | **non** | purgés à l'installation |
| Utilisateur | `celia` (sans mot de passe, autologin openbox) | compte choisi dans Calamares (mot de passe, groupe `sudo`, zsh) | aucune connexion automatique installée |
| Docker au boot (linger) | posé pour `celia` (hook 0610) | posé pour l'utilisateur créé (`postinstall`) ; autre compte : `sudo loginctl enable-linger <user>` | daemon rootless par compte, cloisonné |
| Cron (`/etc/cron.allow`, 0600) | `root`, `celia` | `root` + utilisateur créé | réécrit par `postinstall` |
| `machine-id` | régénéré à chaque session (overlay) | régénéré à l'installation (module `machineid`) | identité unique par machine |
| Clés d'hôte SSH | régénérées à chaque session | régénérées au premier boot | **aucune clé dans l'ISO** : uniques par machine |
| Clefs SSH utilisateurs | aucune générée | aucune générée | chacun crée la sienne (`ssh-keygen`) |
| GRUB | menu de l'ISO, délai 3 s | délai 1 s, entrées « The Force GNU/Linux » | |
| Nom de machine | `kids-pc` | `${prénom}-pc` (module `users`) | |
| Langue / clavier | `fr_FR.UTF-8` / AZERTY latin9 | idem | hérité du live (hook 1030) |
| Sources APT | miroir `ftp.univ-pau.fr` (listes purgées du squashfs, hook 0540) | idem, hérité | `security.debian.org` pour les MAJ de sécurité |
| Services masqués | ModemManager, NM-wait-online, bluetooth, avahi, cups, ctrl-alt-del | idem | |

## Configuration des éléments

| Élément | Réglages | Fichier(s) |
|---|---|---|
| Noyau (sysctl) | `kptr_restrict=2`, `dmesg_restrict=1`, ASLR complet, `ptrace_scope=2` (Yama), kexec off, BPF non privilégié off + JIT durci, `perf_event_paranoid=4`, `mmap_min_addr=65536`, `protected_{fifos,regular,hardlinks,symlinks}` | `etc/sysctl.d/98-hardening.conf` |
| Noyau (cmdline) | `pti=on slab_nomerge init_on_alloc=1 init_on_free=1 page_alloc.shuffle=1` | `auto/config`, `config/binary` |
| Réseau noyau | `rp_filter`, redirects ICMP off, syncookies, martians loggés ; ICMPv6/NDP préservés | `etc/sysctl.d/98-hardening.conf` |
| SSH | mot de passe **assumé** (accès distant) + `PermitRootLogin no`, `MaxAuthTries 3`, `LoginGraceTime 30`, `MaxSessions 4`, `MaxStartups 10:30:60`, forwardings X11/agent/TCP off, `KbdInteractiveAuthentication no`, banner légale | `etc/ssh/sshd_config.d/{10-password-auth,20-hardening}.conf` |
| Clés d'hôte SSH | **aucune dans l'ISO**, générées au premier boot / à chaque session live — uniques par machine | `etc/systemd/system/ssh-hostkeys.service`, hook 0630 |
| Pare-feu | entrée DROP par défaut ; loopback, connexions établies, SSH limité à 3 nouvelles connexions/min, ICMP(v6), DHCP ; sortie libre | `etc/iptables/rules.v4`, `rules.v6` |
| Mots de passe | longueur 12 min, 3 classes min, dictionnaire refusé, `maxrepeat 3`, `usercheck`, `enforcing` | `etc/security/pwquality.conf` |
| Sessions | `umask 027`, pas de core dumps, `maxlogins 10`, bannières légales, cron restreint (`cron.allow` 0600) | `etc/profile.d/99-umask.sh`, `etc/security/limits.d/99-hardening.conf`, `etc/cron.allow`, `etc/issue{,.net}` |
| Audit | identités (`passwd`/`shadow`/`group`…), sudoers, changements d'heure, modules noyau, connexions, montages | `etc/audit/rules.d/99-hardening.rules` |
| Journaux | journald persistant (`/var/log/journal`) | `etc/systemd/journald.conf.d/99-persistent.conf` |
| Mises à jour | security updates Debian automatiques (téléchargement + installation quotidiens) | `etc/apt/apt.conf.d/20auto-upgrades`, hook 0630 |
| Heure | NTP via `systemd-timesyncd`, activé au boot : serveur `ntp.univ-angers.fr`, repli sur le pool Debian — horodatage audit cohérent, TLS valide | `etc/systemd/timesyncd.conf.d/99-ntp.conf`, `config/package-lists/security.list.chroot`, hook 0600 |
| Docker | daemon **rootless par compte utilisateur**, cloisonné : unité utilisateur livrée par `/etc/skel` (avec lien `default.target.wants/`), plages subuid/subgid distinctes, socket `/run/user/<uid>` privé ; linger pour le boot sans session ; runtime `nvidia` par défaut, `DOCKER_HOST` exporté dans `.zshrc`, apparmor | hooks 0600/0610, `etc/skel/.config/systemd/user/docker.service`, `etc/skel/.config/docker/daemon.json`, `etc/docker/daemon.json` |
| SNMP | `trap2sink` vers le collecteur (`snmp_trap_ip`, communauté `snmp_community`) ; snmpd n'écoute **que** en local — seuls les traps sortent | module `postinstall` → `etc/snmp/snmpd.conf` (cible) |
| SMB | montage fstab (`_netdev`) + `/etc/smbcredentials` 0600, seulement si la case est cochée ; identifiants saisis à l'installation, rien en clair sur l'ISO | module `postinstall` (cible) |
| Openbox / lightdm | session unique, menu minimal (xterm, installer, quitter), greeter Yaru-magenta, **aucune connexion automatique** installée | `etc/skel/.config/openbox/{menu,rc}.xml` |
| GRUB / Plymouth | délai 1 s installé (3 s sur l'ISO), `GRUB_DISTRIBUTOR="The Force"`, `quiet splash`, `gfxpayload=keep`, thèmes Debian | `etc/default/grub`, hooks 0520/0525/0560 |
| Mémoire | zram zstd 50 % RAM priorité 100, `vm.swappiness=100`, earlyoom | `etc/default/zramswap`, `etc/sysctl.d/99-zram.conf`, hook 0510 |
| Clavier / locale | fr AZERTY latin9 (console **et** X), `fr_FR.UTF-8`, fuseau Europe/Paris, horloge UTC | `etc/default/keyboard`, `etc/X11/xorg.conf.d/00-keyboard.conf`, hook 1030, module `hwclock` |
| Comptes installés | shell zsh par défaut, groupes `sudo`/`cdrom`/`video`/`netdev`…, mot de passe root exigé, hostname `${prénom}-pc`, linger pour Docker rootless | `etc/default/useradd`, `etc/calamares/modules/users.conf`, module `postinstall` |
