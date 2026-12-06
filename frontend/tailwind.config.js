/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        brand: {
          50: '#eef6ff',
          100: '#dbeafe',
          200: '#bfdbfe',
          300: '#93c5fd',
          400: '#60a5fa',
          500: '#2563eb',
          600: '#1458d4',
          700: '#12449f',
          800: '#103675',
          900: '#0b214f',
          950: '#071631',
        },
        loop: { cyan: '#08c7d6', navy: '#0b214f' },
      },
    },
  },
  plugins: [],
};
