declare global {
  interface Window {
    __RAGANG_HISTORY_ONLY__?: boolean;
  }
}

export const historyOnly = typeof window !== 'undefined' && window.__RAGANG_HISTORY_ONLY__ === true;
