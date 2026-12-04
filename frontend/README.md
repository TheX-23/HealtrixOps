# HealtrixOps Frontend

Autonomous IT Incident Triage & Runbook Execution Command Center.

## Tech Stack
- React 19 + TypeScript + Vite
- Tailwind CSS v4
- TanStack React Query + Axios
- React Router DOM + Zustand + Sonner + Recharts + Lucide React

## Setup

1. Configure environment variables (optional, defaults to `http://localhost:8000`):
   ```bash
   cp .env.example .env
   ```
   To connect to a backend on another machine:
   ```env
   VITE_API_BASE_URL=http://<BACKEND_IP>:8000
   VITE_WS_URL=ws://<BACKEND_IP>:8000/ws/incidents
   ```
   You can also update these at runtime on the **Settings** page.

2. Install dependencies and start the dev server:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```

3. Build for production:
   ```bash
   npm run build
   ```
