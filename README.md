# BWB Algorithm Simulator — Versión Web

Simulador del algoritmo Black-White Bakery (exclusión mutua acotada),
convertido a aplicación web con Flask. Cada visitante tiene su propia
simulación independiente. Los eventos se guardan en PostgreSQL (Neon)
y se puede exportar un reporte en PDF.

## Estructura del proyecto

```
bwb_web/
├── app.py                 → backend Flask (lógica BWB + rutas API)
├── requirements.txt       → dependencias Python
├── Procfile                → comando de arranque para Render
├── render.yaml             → configuración automática de Render (opcional)
├── neon_setup.sql          → SQL de referencia para la tabla en Neon
├── .gitignore
├── templates/
│   └── index.html          → página principal
└── static/
    ├── css/style.css        → estilos (tema neón oscuro)
    └── js/app.js             → lógica del frontend (fetch a la API)
```

---

## PASO 1 — Subir el proyecto a GitHub

1. Crea una cuenta en [github.com](https://github.com) si no tienes una.
2. Entra a GitHub y crea un **repositorio nuevo** (botón verde "New repository").
   - Nombre sugerido: `bwb-simulator`
   - Déjalo público o privado, como prefieras.
   - **No** marques "Add a README" (ya tenemos uno).
3. En tu computadora, abre una terminal dentro de la carpeta `bwb_web/` y ejecuta:

   ```bash
   git init
   git add .
   git commit -m "Primera versión del simulador BWB web"
   git branch -M main
   git remote add origin https://github.com/TU_USUARIO/bwb-simulator.git
   git push -u origin main
   ```

   (Reemplaza `TU_USUARIO` por tu nombre de usuario de GitHub. Si no tienes
   `git` instalado, descárgalo de [git-scm.com](https://git-scm.com)).

4. Recarga la página de tu repositorio en GitHub: deberías ver todos los
   archivos subidos.

---

## PASO 2 — Crear la base de datos en Neon

1. Ve a [neon.tech](https://neon.tech) y crea una cuenta (puedes entrar con tu cuenta de GitHub).
2. Crea un **nuevo proyecto** (botón "New Project").
   - Nombre sugerido: `bwb-simulator`
   - Elige la región más cercana a ti.
3. Cuando se cree el proyecto, Neon te mostrará una **cadena de conexión**
   (Connection String), con un formato similar a:

   ```
   postgresql://usuario:contraseña@ep-xxxxx.us-east-2.aws.neon.tech/neondb?sslmode=require
   ```

4. **Copia esa cadena completa** — la vas a necesitar en el Paso 3.
   (No necesitas correr ningún SQL manualmente: la app crea la tabla
   sola al iniciar. El archivo `neon_setup.sql` queda solo de referencia
   por si quieres crearla tú mismo desde el editor SQL de Neon).

---

## PASO 3 — Desplegar en Render

1. Ve a [render.com](https://render.com) y crea una cuenta (puedes entrar con GitHub).
2. Click en **"New +"** → **"Web Service"**.
3. Conecta tu cuenta de GitHub y selecciona el repositorio `bwb-simulator`
   que subiste en el Paso 1.
4. Configura el servicio:
   - **Name**: `bwb-simulator` (o el que quieras)
   - **Region**: la más cercana a ti
   - **Branch**: `main`
   - **Runtime**: `Python 3`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app:app`
   - **Plan**: `Free` (suficiente para una demo)
5. Antes de crear el servicio, agrega las **variables de entorno**
   (sección "Environment Variables" o "Advanced"):

   | Key            | Value                                                |
   |----------------|-------------------------------------------------------|
   | `DATABASE_URL` | la cadena de conexión que copiaste de Neon en el Paso 2 |
   | `SECRET_KEY`   | cualquier texto largo y aleatorio, ej: `a8f3k2m9x...`   |

6. Click en **"Create Web Service"**. Render va a instalar las
   dependencias y arrancar la app automáticamente (tarda 1-3 minutos
   la primera vez).
7. Cuando termine, Render te da una URL pública como:

   ```
   https://bwb-simulator.onrender.com
   ```

   Esa es tu simulador, ya en línea.

### Notas sobre el plan gratuito de Render
- El servicio "duerme" tras ~15 minutos sin tráfico y demora unos
  segundos en despertar con la siguiente visita — es normal.
- Cada simulación vive en la memoria del servidor mientras esté
  despierto; si el servicio se reinicia, las simulaciones activas
  se reinician (los eventos ya guardados en Neon no se pierden).

---

## PASO 4 — Actualizaciones futuras

Cada vez que quieras subir cambios:

```bash
git add .
git commit -m "Descripción del cambio"
git push
```

Render detecta el push a `main` automáticamente y vuelve a desplegar
la app sin que tengas que hacer nada más.

---

## Probarlo en tu computadora antes de subirlo (opcional)

```bash
cd bwb_web
python -m venv venv
source venv/bin/activate        # En Windows: venv\Scripts\activate
pip install -r requirements.txt
export DATABASE_URL="tu_cadena_de_neon"   # En Windows: set DATABASE_URL=...
python app.py
```

Luego abre `http://localhost:5000` en tu navegador.
