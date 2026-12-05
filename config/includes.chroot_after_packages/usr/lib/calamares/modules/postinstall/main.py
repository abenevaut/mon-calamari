#!/usr/bin/env python3
# =============================================================================
# Module job Calamares "postinstall" — etapes personnalisees au moment de
# l'installation, appliquees sur la cible montee (rootMountPoint).
#
# - IP statique + DNS, collecteur SNMP, commentaire de clef : lus dans
#   /etc/calamares/modules/postinstall.conf (cle = valeur, cle vide = ignore).
# - Identifiants SMB + case "monter au demarrage" : saisis INTERACTIVEMENT
#   via un formulaire zenity (rien n'est stocke en clair sur l'ISO) ; les
#   cles smb_* de la conf servent de repli si zenity est indisponible.
#
# Etapes :
#   - static_ip / static_prefix / static_gateway / dns_servers :
#       profil NetworkManager StaticLAN.nmconnection dans la cible
#   - snmp_trap_ip : snmpd de la cible envoie ses traps (logs) vers ce
#       collecteur (trap2sink), service active
#   - SMB : si la case est cochee, //serveur/partage monte au boot
#       (fstab + /etc/smbcredentials 0600 dans la cible) ; dans tous les
#       cas, la clef SSH publique est deposee sur le partage (smbclient)
#   - clef ed25519 generee dans la cible (root + utilisateur du module
#       "users" si connu)
#   - linger systemd + cron.allow pour l'utilisateur cree par le module
#       "users" : son daemon Docker rootless (unite utilisateur livree par
#       /etc/skel) demarre au boot, comme "lisa" sur le live
#
# Login/mot de passe du nouvel utilisateur et mot de passe root : module
# Calamares "users" (etc/calamares/modules/users.conf).
# =============================================================================

import os
import subprocess

import libcalamares

CONF_PATH = "/etc/calamares/modules/postinstall.conf"


def read_conf():
    cfg = {}
    with open(CONF_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            cfg[key.strip()] = value.strip()
    return cfg


def write_target(root, path, content, mode=0o644):
    full = os.path.join(root, path.lstrip("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(content)
    os.chmod(full, mode)


def append_target(root, path, line):
    full = os.path.join(root, path.lstrip("/"))
    with open(full, "a", encoding="utf-8") as f:
        f.write(line.rstrip("\n") + "\n")


def chroot(root, *cmd):
    subprocess.check_call(["chroot", root] + [str(c) for c in cmd])


def prompt_smb(cfg):
    """Formulaire interactif (zenity) : serveur/partage/utilisateur/mot de
    passe SMB + case a cocher 'monter au demarrage'. Repli sur la conf."""
    fallback = {
        "smb_server": cfg.get("smb_server", ""),
        "smb_share": cfg.get("smb_share", ""),
        "smb_user": cfg.get("smb_user", ""),
        "smb_password": cfg.get("smb_password", ""),
        "smb_automount": cfg.get("smb_automount", "true").lower() in ("1", "true", "yes", "on"),
    }
    try:
        out = subprocess.check_output([
            "zenity", "--forms", "--width=520",
            "--title=Serveur SMB",
            "--text=Connexion au partage SMB (depot de la cle publique). Laissez vide pour ignorer.",
            "--add-entry=Serveur (hote ou IP)",
            "--add-entry=Partage",
            "--add-entry=Utilisateur",
            "--add-password=Mot de passe",
            "--add-checkbox=Monter automatiquement le partage au demarrage",
            "--separator=|",
        ], stderr=subprocess.DEVNULL).decode("utf-8").strip()
    except (FileNotFoundError, subprocess.CalledProcessError):
        libcalamares.utils.warn("postinstall: zenity indisponible ou annule, repli sur postinstall.conf.")
        return fallback
    parts = out.split("|")
    while len(parts) < 5:
        parts.append("")
    server, share, user, password, automount = parts[:5]
    if not server.strip():
        return fallback
    return {
        "smb_server": server.strip(),
        "smb_share": share.strip(),
        "smb_user": user.strip(),
        "smb_password": password,
        "smb_automount": automount.strip().upper() == "TRUE",
    }


def set_static_ip(root, cfg):
    ip = cfg.get("static_ip", "")
    prefix = cfg.get("static_prefix", "")
    gateway = cfg.get("static_gateway", "")
    dns = cfg.get("dns_servers", "")
    if not (ip and prefix and gateway):
        libcalamares.utils.warn("postinstall: IP statique incomplete, etape ignoree.")
        return
    address = "%s/%s,%s" % (ip, prefix, gateway)
    dns_line = ("dns=%s\n" % dns.replace(",", ";")) if dns else ""
    content = (
        "[connection]\n"
        "id=StaticLAN\n"
        "type=ethernet\n"
        "interface-name=*\n"
        "\n"
        "[ipv4]\n"
        "method=manual\n"
        "address1=%s\n"
        "%s"
        "\n"
        "[ipv6]\n"
        "method=auto\n" % (address, dns_line)
    )
    write_target(root,
                 "/etc/NetworkManager/system-connections/StaticLAN.nmconnection",
                 content, 0o600)
    libcalamares.utils.debug("postinstall: IP statique %s ecrite dans la cible." % address)


def set_snmp(root, cfg):
    trap_ip = cfg.get("snmp_trap_ip", "")
    if not trap_ip:
        libcalamares.utils.warn("postinstall: snmp_trap_ip vide, etape ignoree.")
        return
    community = cfg.get("snmp_community", "public")
    # snmpd n'ECOUTE QUE en local : seuls les traps sortent vers le collecteur
    # (le pare-feu refuse deja l'entrant, on ne depend pas que de lui).
    write_target(root, "/etc/snmp/snmpd.conf",
                 "# Envoi des traps SNMP (logs) vers le collecteur.\n"
                 "agentAddress udp:127.0.0.1:161\n"
                 "trap2sink %s %s\n" % (trap_ip, community))
    try:
        chroot(root, "systemctl", "enable", "snmpd.service")
    except subprocess.CalledProcessError:
        libcalamares.utils.warn("postinstall: activation de snmpd dans la cible en echec.")
    libcalamares.utils.debug("postinstall: collecteur SNMP %s configure." % trap_ip)


def set_smb(root, smb):
    """Monte le partage au boot UNIQUEMENT si la case etait cochee ;
    dans tous les cas, le point de montage est cree dans la cible."""
    server = smb["smb_server"]
    share = smb["smb_share"]
    os.makedirs(os.path.join(root, "mnt/smb"), exist_ok=True)
    if smb["smb_automount"]:
        write_target(root, "/etc/smbcredentials",
                     "username=%s\npassword=%s\n" % (smb["smb_user"], smb["smb_password"]),
                     0o600)
        append_target(root, "/etc/fstab",
                      "//%s/%s /mnt/smb cifs credentials=/etc/smbcredentials,iocharset=utf8,_netdev 0 0"
                      % (server, share))
        libcalamares.utils.debug("postinstall: montage auto au boot de //%s/%s." % (server, share))
    else:
        libcalamares.utils.debug("postinstall: montage auto du partage SMB desactive (case non cochee).")


def set_user_services(root):
    """Linger systemd + cron pour l'utilisateur cree par le module "users".

    Sans linger, le gestionnaire systemd utilisateur ne demarre qu'a la
    premiere ouverture de session : le daemon Docker rootless (unite livree
    par /etc/skel) ne tournerait pas au boot. Meme mecanisme que le hook
    0610 pour "lisa" (live). cron.allow (root + lisa dans l'image) est
    reecrit : root + l'utilisateur reellement cree."""
    username = libcalamares.globalstorage.value("username")
    if not username:
        libcalamares.utils.warn("postinstall: aucun utilisateur cree, linger/cron ignores.")
        return
    linger_dir = os.path.join(root, "var/lib/systemd/linger")
    os.makedirs(linger_dir, exist_ok=True)
    linger = os.path.join(linger_dir, username)
    if not os.path.exists(linger):
        with open(linger, "w"):
            pass
    write_target(root, "/etc/cron.allow", "root\n%s\n" % username, 0o600)
    libcalamares.utils.debug("postinstall: linger + cron.allow pour %s." % username)


def gen_ssh_key(root, comment):
    chroot(root, "bash", "-c",
           "mkdir -p /root/.ssh && "
           "ssh-keygen -t ed25519 -f /root/.ssh/id_ed25519 -N '' -C '%s' -q" % comment)
    pub = os.path.join(root, "root/.ssh/id_ed25519.pub")
    username = libcalamares.globalstorage.value("username")
    if username:
        chroot(root, "bash", "-c",
               "mkdir -p /home/%s/.ssh && "
               "ssh-keygen -t ed25519 -f /home/%s/.ssh/id_ed25519 -N '' -C '%s' -q"
               % (username, username, comment))
        chroot(root, "chown", "-R", "%s:%s" % (username, username),
               "/home/%s/.ssh" % username)
        user_pub = os.path.join(root, "home", username, ".ssh/id_ed25519.pub")
        if os.path.exists(user_pub):
            pub = user_pub
    return pub if os.path.exists(pub) else None


def upload_key_to_smb(smb, pub):
    if not (pub and smb["smb_server"] and smb["smb_share"]):
        libcalamares.utils.warn("postinstall: upload SMB ignore (clef ou serveur absent).")
        return
    creds = "/root/.smbcreds-postinstall"
    with open(creds, "w", encoding="utf-8") as f:
        f.write("username=%s\npassword=%s\n" % (smb["smb_user"], smb["smb_password"]))
    os.chmod(creds, 0o600)
    try:
        remote = "id_ed25519-%s.pub" % (libcalamares.globalstorage.value("username") or "root")
        subprocess.check_call(["smbclient", "//%s/%s" % (smb["smb_server"], smb["smb_share"]),
                               "-A", creds, "-c", "put %s %s" % (pub, remote)])
        libcalamares.utils.debug("postinstall: clef publique deposee sur //%s/%s (%s)."
                                  % (smb["smb_server"], smb["smb_share"], remote))
    finally:
        os.unlink(creds)


def run():
    cfg = read_conf()
    root = libcalamares.globalstorage.value("rootMountPoint")
    if not root:
        raise RuntimeError("postinstall: rootMountPoint absent du GlobalStorage.")

    smb = prompt_smb(cfg)

    set_static_ip(root, cfg)
    set_snmp(root, cfg)
    set_smb(root, smb)
    set_user_services(root)

    pub = gen_ssh_key(root, cfg.get("ssh_key_comment", "theForce-installe"))
    upload_key_to_smb(smb, pub)

    return None
