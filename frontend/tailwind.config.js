/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'monospace'],
      },
      colors: {
        navy: {
          950: '#070d18',
          900: '#0b1424',
          850: '#101b30',
          800: '#16243d',
          700: '#1f3254',
        },
      },
    },
  },
  plugins: [],
}
