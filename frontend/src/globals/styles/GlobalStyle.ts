import { createGlobalStyle } from 'styled-components';
import PretendardVariable from '../../assets/fonts/PretendardVariable.woff2';

export const GlobalStyle = createGlobalStyle`
  @font-face {
    font-family: 'RAGANG Pretendard';
    src: url(${PretendardVariable}) format('woff2');
    font-style: normal;
    font-weight: 400 700;
    font-display: swap;
  }
  :root {
    color-scheme: light;
    --app-bg: #fafafa;
    --app-bg-dot: #d9d9d9;
    --surface: #ffffff;
    --surface-soft: #f1f1f1;
    --text: #111111;
    --muted: #5c5c5c;
    --border: #e2e2e2;
    --control-border: #8a8a8a;
    --accent: #111111;
    --accent-soft: #ebebeb;
    --success: #087566;
    --success-soft: #e8f5f1;
    --danger: #b42338;
    --danger-soft: #fff0f2;
    --font-family: 'RAGANG Pretendard', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
  }
  * { box-sizing: border-box; }
  html { min-width: 320px; scroll-behavior: smooth; }
  body {
    margin: 0;
    padding: 0;
    background-color: var(--app-bg);
    background-image: radial-gradient(var(--app-bg-dot) 1px, transparent 1px);
    background-size: 20px 20px;
    color: var(--text);
    font-family: var(--font-family);
    font-size: 14px;
    font-weight: 400;
    line-height: 1.6;
    word-break: keep-all;
    overflow-wrap: anywhere;
    letter-spacing: -.015em;
    font-synthesis: none;
    font-variant-numeric: tabular-nums;
    -webkit-font-smoothing: antialiased;
  }
  #root { min-height: 100vh; }
  h1, h2, h3, h4, p { margin: 0; }
  h1 { font-size: 28px; line-height: 1.35; font-weight: 700; letter-spacing: -.035em; }
  h2 { font-size: 19px; line-height: 1.45; font-weight: 600; }
  h3 { font-size: 15px; line-height: 1.5; font-weight: 600; }
  a { color: var(--accent); }
  button, input, select, textarea { font: inherit; letter-spacing: inherit; color: inherit; }
  button { cursor: pointer; min-height: 44px; }
  button:disabled { cursor: not-allowed; opacity: .55; }
  input:not([type='checkbox']):not([type='radio']):not([type='range']), select, textarea {
    min-width: 0;
    max-width: 100%;
    min-height: 44px;
    border: 1px solid var(--control-border);
    border-radius: 9px;
    background: var(--surface);
  }
  input::placeholder, textarea::placeholder { color: var(--muted); opacity: .85; }
  input[type='checkbox'], input[type='radio'] { accent-color: var(--accent); }
  img, video { max-width: 100%; }
  pre, code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  :focus-visible { outline: 3px solid var(--accent); outline-offset: 3px; border-radius: 5px; }
  ::selection { background: var(--accent-soft); color: var(--text); }
  * { scrollbar-width: thin; scrollbar-color: #c4c4c4 transparent; }
  ::-webkit-scrollbar { width: 7px; height: 7px; }
  ::-webkit-scrollbar-track { background: transparent; }
  ::-webkit-scrollbar-thumb { background: #c4c4c4; border-radius: 8px; }
  @media (max-width: 640px) { h1 { font-size: 24px; } }
  @media (prefers-reduced-motion: reduce) {
    html { scroll-behavior: auto; }
    *, *::before, *::after { animation-duration: .01ms !important; animation-iteration-count: 1 !important; transition-duration: .01ms !important; scroll-behavior: auto !important; }
  }
`;
