import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    allowedHosts: true,
    hmr: {
      overlay: false,
  },
  fs: {
    deny: [
      ".env",
      ".env.*",
      "*.{crt,pem}",
      "**/.git/**",
      "**/Dockerfile*",
      "**/docker-compose*",
      "**/package*.json",
    ],
  },
},
});