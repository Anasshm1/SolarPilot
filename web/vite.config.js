import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development the screens run on 5173 and every /api call goes to FastAPI (8502):
// the browser sees one address, so the session cookie works without CORS.
export default defineConfig({
  plugins: [react()],
  server: { host: true, proxy: { "/api": "http://127.0.0.1:8502" } },
});
