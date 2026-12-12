# Weather-Aware Truck Routing

Full-stack React + Django REST Framework application that evaluates 3 driving route alternatives against hourly weather forecasts, load weight rules, and travel time.

## External APIs Used
- **Geocoding:** OpenStreetMap Nominatim (`NOMINATIM_BASE_URL`)
- **Routing:** OSRM (`OSRM_BASE_URL`)
- **Weather:** Open-Meteo Forecast API (`OPEN_METEO_BASE_URL`)

No paid API keys are required for the default endpoints. Copy `.env.example` to `.env` if you want to override any URLs or Django settings.

## Local Setup

### 1. Backend (Django + DRF)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py test
python manage.py runserver
```
The API will be available at `http://127.0.0.1:8000/api/`.

### 2. Frontend (React + Vite)
In a second terminal:
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser. Vite proxies `/api` requests to `http://127.0.0.1:8000`.
