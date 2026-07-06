FROM node:20-alpine

WORKDIR /app

# Copy dependency configs
COPY package.json package-lock.json* /app/

# Install dependencies
RUN npm install --legacy-peer-deps

# Copy application files
COPY . /app

# Expose Vite default port
EXPOSE 5173

CMD ["npm", "run", "dev"]
