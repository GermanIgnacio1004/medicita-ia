#!/bin/sh
# Instala Docker en el servidor Ubuntu (se ejecuta UNA vez, dentro de la máquina virtual).
# Uso:  sh scripts/instalar_docker_ubuntu.sh   (o copia y pega los comandos)
set -e
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"
echo "Listo. Cierra la sesión (exit) y vuelve a entrar para usar docker sin sudo."
