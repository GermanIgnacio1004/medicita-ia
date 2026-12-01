#!/bin/sh
# Se ejecuta al iniciar NGINX. Si en .env hay PANEL_PASSWORD, el panel pide usuario y clave;
# si está vacío (uso local) el panel queda abierto.
set -e
if [ -n "$PANEL_PASSWORD" ]; then
  htpasswd -bmc /etc/nginx/.htpasswd "${PANEL_USER:-profesor}" "$PANEL_PASSWORD"
  printf 'auth_basic "MediCita IA";\nauth_basic_user_file /etc/nginx/.htpasswd;\n' > /etc/nginx/auth.conf
  echo "18-auth: panel protegido con usuario y clave"
else
  echo 'auth_basic off;' > /etc/nginx/auth.conf
  echo "18-auth: panel sin clave (modo local)"
fi
