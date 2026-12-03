#!/usr/bin/env python3
# =============================================================================
# Module job Calamares "postinstall" — etapes personnalisees au moment de
# l'installation, appliquees sur la cible montee (rootMountPoint).
#
# Parametres lus dans /etc/calamares/modules/postinstall.conf (cle = valeur) ;
# une cle vide desactive l'etape :
#   - static_ip / static_prefix / static_gateway / dns_servers :
#       IP statique + DNS du systeme installe (profil NetworkManager)
#   - snmp_trap_ip : le systeme installe envoie ses traps SNMP (logs)
#       vers ce collecteur (snmpd, trap2sink)
#   - smb_server / smb_share / smb_user / smb_password :
#       montage SMB au boot du systeme installe (fstab + /etc/smbcredentials)
#   - ssh_key_comment : une clef ed25519 est generee dans la cible (root,
#       et l'utilisateur cree par le module "users" si connu), puis la clef
#       PUBLIQUE est deposee sur le partage SMB avec smbclient
#
# Le choix login/mot de passe du nouvel utilisateur et le mot de passe root
# sont gerees par le module Calamares "users" (etc/calamares/modules/users.conf).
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
    write_target(root, "/etc/snmp/snmpd.conf",
                 "# Envoi des traps SNMP (logs) vers le collecteur.\n"
                 "trap2sink %s public\n" % trap_ip)
    try:
        chroot(root, "systemctl", "enable", "snmpd.service")
    except subprocess.CalledProcessError:
        libcalamares.utils.warn("postinstall: activation de snmpd dans la cible en echec.")
    libcalamares.utils.debug("postinstall: collecteur SNMP %s configure." % trap_ip)


def set_smb(root, cfg):
    server = cfg.get("smb_server", "")
    share = cfg.get("smb_share", "")
    user = cfg.get("smb_user", "")
    password = cfg.get("smb_password", "")
    if not (server and share):
        libcalamares.utils.warn("postinstall: SMB non configure, etape ignoree.")
        return
    write_target(root, "/etc/smbcredentials",
                 "username=%s\npassword=%s\n" % (user, password), 0o600)
    os.makedirs(os.path.join(root, "mnt/smb"), exist_ok=True)
    append_target(root, "/etc/fstab",
                  "//%s/%s /mnt/smb cifs credentials=/etc/smbcredentials,iocharset=utf8,_netdev 0 0"
                  % (server, share))
    libcalamares.utils.debug("postinstall: montage SMB //%s/%s au boot." % (server, share))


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


def upload_key_to_smb(cfg, pub):
    server = cfg.get("smb_server", "")
    share = cfg.get("smb_share", "")
    user = cfg.get("smb_user", "")
    password = cfg.get("smb_password", "")
    if not (pub and server and share):
        libcalamares.utils.warn("postinstall: upload SMB ignore (clef ou serveur absent).")
        return
    creds = "/root/.smbcreds-postinstall"
    with open(creds, "w", encoding="utf-8") as f:
        f.write("username=%s\npassword=%s\n" % (user, password))
    os.chmod(creds, 0o600)
    try:
        remote = "id_ed25519-%s.pub" % (libcalamares.globalstorage.value("username") or "root")
        subprocess.check_call(["smbclient", "//%s/%s" % (server, share), "-A", creds,
                               "-c", "put %s %s" % (pub, remote)])
        libcalamares.utils.debug("postinstall: clef publique deposee sur //%s/%s (%s)."
                                  % (server, share, remote))
    finally:
        os.unlink(creds)


def run():
    cfg = read_conf()
    root = libcalamares.globalstorage.value("rootMountPoint")
    if not root:
        raise RuntimeError("postinstall: rootMountPoint absent du GlobalStorage.")

    set_static_ip(root, cfg)
    set_snmp(root, cfg)
    set_smb(root, cfg)

    pub = gen_ssh_key(root, cfg.get("ssh_key_comment", "kiddux-installe"))
    upload_key_to_smb(cfg, pub)

    return None
