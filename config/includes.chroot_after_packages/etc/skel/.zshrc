# ~/.zshrc : configuration utilisateur zsh.

# Historique
HISTFILE=~/.zsh_history
HISTSIZE=1000
SAVEHIST=1000

# Docker rootless : le client pointe vers le socket du daemon utilisateur
# (le daemon tourne en rootless via systemd --user, avec linger activé).
if [ "$(id -u)" -ge 1000 ]; then
    export DOCKER_HOST="unix:///run/user/$(id -u)/docker.sock"
fi
