import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// 개발 중에는 /api 요청을 FastAPI(127.0.0.1:8001)로 넘긴다. 서버는 이 PC에서만 연다.
export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    proxy: { "/api": { target: "http://127.0.0.1:8001", changeOrigin: false } },
  },
});
