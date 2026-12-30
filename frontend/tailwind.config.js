/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        primary: '#7C3AED',
        'primary-deep': '#6D28D9',
        'primary-light': '#F5F3FF',
        'primary-selected': '#EDE9FE',
        'primary-hover': '#5B21B6',
        surface: '#FFFFFF',
        sidebar: '#FAF9FF',
        ink: '#1E1B4B',
        muted: '#64748B',
        line: '#E9E5F5',
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', '"Inter"', '"Noto Sans Tamil"', 'sans-serif'],
      },
      boxShadow: {
        soft: '0 8px 30px -14px rgba(124, 58, 237, 0.14)',
        card: '0 2px 12px -4px rgba(30, 27, 75, 0.06)',
        floating: '0 10px 32px -12px rgba(124, 58, 237, 0.18)',
      },
      borderRadius: {
        card: '16px',
        bubble: '18px',
      },
    },
  },
  plugins: [],
};
