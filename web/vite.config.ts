import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Dev: the page runs on :5173 and proxies API/media to the Python server on :8000.
// Prod: `npm run build` -> web/dist, served by FastAPI at "/" on the same origin.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": "http://127.0.0.1:8000",
      "/media": "http://127.0.0.1:8000",
    },
  },
});
