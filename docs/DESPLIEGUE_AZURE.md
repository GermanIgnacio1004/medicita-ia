# Despliegue de MediCita IA en Azure (paso a paso)

Resultado: el profesor entra con un link (`https://medicita-XXXX.<region>.cloudapp.azure.com`),
un usuario y una clave, sin instalar ni ejecutar nada.

Lo que se crea en Azure: un **grupo de recursos**, una **máquina virtual Ubuntu** (IaaS) con **IP pública fija**,
una **red virtual** y un **grupo de seguridad de red (NSG)** que solo deja pasar los puertos 22, 80 y 443.
Dentro de la máquina corre el mismo `docker-compose.yml` del proyecto.

## 0. Subir la versión nueva a GitHub (una persona del grupo)

Copia el contenido del proyecto nuevo sobre tu carpeta `medicita-ia` y, en PowerShell:

```powershell
cd $HOME\Documents\medicita-ia
git pull
git add .
git status          # NO deben aparecer .env, data/ ni .venv/
git commit -m "Version cloud: PostgreSQL, NGINX, monitoreo y despliegue en Azure"
git push
```

## 1. Cuenta de Azure

1. Entra a https://azure.microsoft.com/free/students/ y pulsa **Activate now**.
2. Inicia sesión con tu correo de la universidad (@utp.edu.pe). No pide tarjeta.
3. Si te rechaza el correo, avísame o usa Google Cloud (https://cloud.google.com/free, pide tarjeta).

## 2. Llave SSH (en tu PC, PowerShell)

Es la "llave" para entrar al servidor sin contraseña.

```powershell
ssh-keygen -t ed25519 -f $HOME\.ssh\azure_medicita
```

Pulsa Enter dos veces (sin frase). Luego copia la parte pública:

```powershell
Get-Content $HOME\.ssh\azure_medicita.pub | Set-Clipboard
```

## 3. Crear la máquina virtual

Entra a https://portal.azure.com → **Virtual machines** → **Create** → **Azure virtual machine**.

| Campo | Valor |
|---|---|
| Subscription | Azure for Students |
| Resource group | **Create new** → `rg-medicita` |
| Virtual machine name | `vm-medicita` |
| Region | La más cercana que te deje (si da error de región o tamaño, prueba otra) |
| Image | **Ubuntu Server 24.04 LTS - x64 Gen2** |
| Size | `Standard_B2s` (2 vCPU, 4 GiB). Si no aparece, cualquiera con **4 GiB o más** |
| Authentication type | **SSH public key** |
| Username | `azureuser` |
| SSH public key source | **Use existing public key** → pega (Ctrl+V) lo que copiaste |
| Public inbound ports | **Allow selected ports** → marca **SSH (22), HTTP (80) y HTTPS (443)** |

Deja el resto igual y pulsa **Review + create** → **Create**. Tarda 1 a 2 minutos.

## 4. IP fija y nombre público

1. Al terminar, **Go to resource**.
2. Pulsa la **Public IP address** (en Overview).
3. En **Configuration**: **Assignment = Static**, y en **DNS name label** escribe algo único, por ejemplo `medicita-g2`. **Save**.
4. Aparece el nombre completo, algo como `medicita-g2.<region>.cloudapp.azure.com`. **Ese será el link del proyecto.**

## 5. Entrar al servidor

```powershell
ssh -i $HOME\.ssh\azure_medicita azureuser@medicita-g2.<region>.cloudapp.azure.com
```

Escribe `yes` la primera vez. Si ves `azureuser@vm-medicita:~$`, ya estás dentro.

## 6. Instalar Docker (dentro del servidor)

```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
exit
```

Vuelve a entrar con el comando del paso 5 y comprueba:

```bash
docker --version
docker compose version
```

## 7. Bajar el proyecto y configurarlo

```bash
git clone https://github.com/kimberlypaz/medicita-ia.git
cd medicita-ia
cp .env.example .env
nano .env
```

Completa estas líneas (se guarda con **Ctrl+O**, Enter, y se sale con **Ctrl+X**):

```
TELEGRAM_TOKEN=el_token_del_bot
OPENAI_API_KEY=la_clave_sk
POSTGRES_PASSWORD=una_clave_solo_letras_y_numeros
GRAFANA_PASSWORD=otra_clave_solo_letras_y_numeros
PANEL_USER=profesor
PANEL_PASSWORD=la_clave_que_le_daras_al_profesor
SITE_ADDRESS=medicita-g2.<region>.cloudapp.azure.com
PUBLIC_URL=https://medicita-g2.<region>.cloudapp.azure.com
```

> Antes de seguir: **apaga el bot en tu PC** (`docker compose down`). Con el mismo token solo puede haber un bot encendido.

## 8. Encender todo

```bash
docker compose up -d --build
docker compose ps
```

La primera vez tarda entre 5 y 10 minutos. Todos los servicios deben quedar `Up` (los que tienen healthcheck, `healthy`).
Para ver que HTTPS se activó: `docker compose logs caddy | grep -i certificate`.
Para cargar citas de ejemplo: `docker compose exec bot python -m app.datos_demo`.

## 9. Probar

- Panel: `https://medicita-g2.<region>.cloudapp.azure.com` → pide usuario y clave.
- Grafana: `https://medicita-g2.<region>.cloudapp.azure.com/grafana/` → usuario `admin` y `GRAFANA_PASSWORD`.
- Bot: escríbele en Telegram.

## 10. Qué le envías al profesor

- El link del panel, el usuario y la clave.
- El link de Grafana. Mejor crea un usuario de solo lectura para él (Grafana → Administration → Users → New user, rol **Viewer**) y no le des el `admin`.
- El enlace del repositorio y del video.

## 11. Costos y cuidado del crédito

- Revisa el crédito restante en el portal: **Cost Management + Billing**. Crea un presupuesto con alerta (Budgets).
- La máquina cobra mientras está encendida. Mantenla prendida hasta que el profesor califique.
- Después: en la página de la máquina, **Stop** (queda "Stopped (deallocated)" y deja de cobrar cómputo), o borra el grupo de recursos `rg-medicita` para eliminar todo.

## 12. Actualizar el proyecto después

```bash
cd medicita-ia
git pull
docker compose up -d --build
```

## Problemas frecuentes

| Síntoma | Solución |
|---|---|
| `Permission denied (publickey)` al entrar por SSH | Revisa la ruta de la llave (`-i ...azure_medicita`) y el usuario `azureuser` |
| La página no carga | En la máquina → **Networking**: deben existir reglas de entrada para 80 y 443 |
| No sale el candado de HTTPS | Revisa que el nombre DNS del paso 4 esté guardado y que `SITE_ADDRESS` esté bien escrito. Como plan B: `SITE_ADDRESS=:80`, `PUBLIC_URL=http://medicita-g2.<region>.cloudapp.azure.com` y `docker compose up -d` |
| El bot no responde y el log dice `Conflict` | Hay otro bot con el mismo token encendido (tu PC u otra persona) |
| `permission denied` al usar docker | Cierra la sesión SSH y vuelve a entrar (paso 6) |
| El servidor va lento o se reinicia | Mira `docker stats`; pasa a una máquina con 8 GiB de RAM (Resize en el portal) |

## Para el informe (Fase 1 y 2)

- **Modelo de despliegue:** IaaS en Azure (máquina virtual Ubuntu con Docker Compose); se descartó PaaS porque el bot necesita un proceso permanente y el control de la red interna.
- **Red en dos capas:** en Azure, red virtual + NSG que solo abre 22, 80 y 443; dentro de la máquina, 4 redes de Docker (pública, aplicación, datos y salida), con la base de datos aislada.
- **Seguridad:** HTTPS automático (Caddy), clave de acceso al panel, secretos solo en `.env`, contenedores sin privilegios, PostgreSQL sin puertos publicados.
