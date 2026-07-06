/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        primary: {
          50: '#f0f4f9',
          100: '#e1e9f2',
          200: '#c2d3e5',
          300: '#a3bdd9',
          400: '#6491be',
          500: '#1b365d', // Dark Blue
          600: '#183154',
          700: '#142946',
          800: '#102138',
          900: '#0d1a2b',
        }
      }
    },
  },
  plugins: [],
}
