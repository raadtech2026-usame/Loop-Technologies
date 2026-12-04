/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        brand: {
          50: '#eefaf7',
          100: '#d5f2ea',
          500: '#0f766e',
          600: '#0d655e',
          700: '#0a504a',
          900: '#063330',
        },
      },
    },
  },
  plugins: [],
};
