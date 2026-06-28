import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    port: 5174,
    allowedHosts: ["chunky.local"],
    proxy: {
      "/stats": "http://127.0.0.1:5000",
      "/browse": "http://127.0.0.1:5000",
      "/files": "http://127.0.0.1:5000",
      "/documents": "http://127.0.0.1:5000",
      "/search": "http://127.0.0.1:5000",
      "/semantic-search": "http://127.0.0.1:5000",
      "/embeddings": "http://127.0.0.1:5000",
      "/workers": "http://127.0.0.1:5000",
      "/ideas": "http://127.0.0.1:5000",
      "/concepts": "http://127.0.0.1:5000",
      "/concept-suggestions": "http://127.0.0.1:5000",
      "/graph": "http://127.0.0.1:5000",
      "/ingest": "http://127.0.0.1:5000"
    }
  }
});
