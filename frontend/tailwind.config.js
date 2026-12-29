/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        primary: '#7C3AED',
        'primary-deep': '#6D28D9',
        'primary-light': '#EDE9FE',
        'primary-hover': '#5B21B6',
        surface: '#FFFFFF',
        'surface-soft': '#F8F7FF',
        ink: '#1E1B4B',
        muted: '#64748B',
        line: '#E9E5F5',
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', '"Inter"', '"Noto Sans Tamil"', 'sans-serif'],
      },
      boxShadow: {
        violet: '0 8px 30px -12px rgba(124, 58, 237, 0.16)',
        'violet-sm': '0 4px 16px -6px rgba(124, 58, 237, 0.14)',
      },
      borderRadius: {
        card: '16px',
        bubble: '18px',
      },
    },
  },
  plugins: [],
};
