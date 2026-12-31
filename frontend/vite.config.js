import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";

const proxy = { "/api/": "http://127.0.0.1:5000" };

export default defineConfig({
  plugins: [react()],
  server: { proxy },
  preview: { proxy },
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
    },
  },
});
