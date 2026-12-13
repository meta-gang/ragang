import { useSyncExternalStore } from 'react';
import { english } from './messages';

/**
 * Korean source copy is the message key, so Korean needs no table. To add a language, write a table
 * like `messages.ts` and register it here: the header selector and the saved choice follow this list.
 */
const languages = {
  ko: { name: '한국어', messages: {} as Readonly<Record<string, string>> },
  en: { name: 'English', messages: english },
};
export type Locale = keyof typeof languages;
/** Languages offered by the selector, in display order. */
export const locales = (Object.keys(languages) as Locale[]).map((id) => ({ id, name: languages[id].name }));
/** Whether a stored or detected value names a supported language. */
export const isLocale = (value: unknown): value is Locale =>
  typeof value === 'string' && Object.hasOwn(languages, value);

const key = 'ragang.locale';
const listeners = new Set<() => void>();
const savedLocale = (): Locale => {
  if (typeof window === 'undefined') return 'ko';
  let saved: string | null = null;
  try {
    saved = window.localStorage.getItem(key);
  } catch {
    /* storage can be blocked */
  }
  if (isLocale(saved)) return saved;
  const preferred = window.navigator?.language?.toLowerCase().split('-')[0];
  return isLocale(preferred) ? preferred : 'en';
};
let locale = savedLocale();
const subscribe = (listener: () => void) => {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
};
/** Returns the active language outside React. */
export const getLanguage = () => locale;
/** Returns the active language and re-renders the component when it changes. */
export const useLanguage = () => useSyncExternalStore(subscribe, getLanguage, getLanguage);

/** Switches the language, notifies subscribers and remembers the choice when storage is available. */
export function setLanguage(next: Locale) {
  locale = next;
  try {
    window.localStorage.setItem(key, next);
  } catch {
    /* selection works without storage */
  }
  listeners.forEach((listener) => listener());
}

/**
 * Translate application copy. User questions, answers, evidence and labels stay literal.
 * `{0}` inserts a value; `{0|case|cases}` picks the singular or plural word for that value.
 */
export function t(message: string, ...values: unknown[]) {
  const { messages } = languages[locale];
  const template = Object.hasOwn(messages, message) ? messages[message] : message;
  return template.replace(/\{(\d+)(?:\|([^|{}]*)\|([^|{}]*))?\}/g, (match, index, one, many) => {
    if (Number(index) >= values.length) return match;
    const value = values[Number(index)];
    return one === undefined ? String(value) : Number(value) === 1 ? one : many;
  });
}
