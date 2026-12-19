# Frontend: compila e serve com o vite preview. O proxy /api (HTTP e WebSocket)
# vai para API_URL, definido no docker-compose (http://api:8000).
FROM node:22-alpine

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY . .
RUN npm run build

EXPOSE 5173
CMD ["npx", "vite", "preview", "--host", "0.0.0.0", "--port", "5173", "--strictPort"]
