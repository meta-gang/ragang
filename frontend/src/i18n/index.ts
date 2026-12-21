import { useSyncExternalStore } from 'react';
import { english } from './messages';
import { chinese } from './locales/zh';
import { traditionalChinese } from './locales/zh-TW';
import { japanese } from './locales/ja';
import { spanish } from './locales/es';
import { french } from './locales/fr';
import { german } from './locales/de';
import { portuguese } from './locales/pt';
import { russian } from './locales/ru';
import { vietnamese } from './locales/vi';
import { indonesian } from './locales/id';

type Messages = Readonly<Record<string, string>>;
/**
 * Korean source copy is the message key, so Korean needs no table. To add a language, write a table
 * like `messages.ts` and register it here: the header selector and the saved choice follow this list.
 * Each name is written in its own language, after the flag of the country whose usage it follows.
 */
const languages: Record<string, { flag: string; name: string; messages: Messages }> = {
  ko: { flag: '🇰🇷', name: '한국어', messages: {} },
  en: { flag: '🇺🇸', name: 'English', messages: english },
  zh: { flag: '🇨🇳', name: '简体中文', messages: chinese },
  'zh-TW': { flag: '🇹🇼', name: '繁體中文', messages: traditionalChinese },
  ja: { flag: '🇯🇵', name: '日本語', messages: japanese },
  es: { flag: '🇪🇸', name: 'Español', messages: spanish },
  fr: { flag: '🇫🇷', name: 'Français', messages: french },
  de: { flag: '🇩🇪', name: 'Deutsch', messages: german },
  pt: { flag: '🇧🇷', name: 'Português', messages: portuguese },
  ru: { flag: '🇷🇺', name: 'Русский', messages: russian },
  vi: { flag: '🇻🇳', name: 'Tiếng Việt', messages: vietnamese },
  id: { flag: '🇮🇩', name: 'Bahasa Indonesia', messages: indonesian },
};
export type Locale = string;
/** Languages offered by the selector, in display order. */
export const locales = Object.keys(languages).map((id) => ({ id, flag: languages[id].flag, name: languages[id].name }));
/** Whether a stored or detected value names a supported language. */
export const isLocale = (value: unknown): value is Locale =>
  typeof value === 'string' && Object.hasOwn(languages, value);

/** Maps a browser language tag such as `zh-Hant-HK` or `pt-PT` to the closest supported language. */
export function matchLocale(tag: unknown): Locale | undefined {
  if (typeof tag !== 'string' || !tag) return undefined;
  const parts = tag.toLowerCase().replace(/_/g, '-').split('-');
  if (parts[0] === 'zh') return parts.some((part) => ['hant', 'tw', 'hk', 'mo'].includes(part)) ? 'zh-TW' : 'zh';
  // Older browsers still report Indonesian with its withdrawn code.
  const base = parts[0] === 'in' ? 'id' : parts[0];
  return isLocale(base) ? base : undefined;
}

/** Whether `n` takes the singular word in `language` (French, for one, treats 0 as singular). */
const singular = (n: number, language: Locale) =>
  typeof Intl !== 'undefined' && typeof Intl.PluralRules === 'function'
    ? new Intl.PluralRules(language).select(n) === 'one'
    : n === 1;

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
  const navigator = window.navigator;
  const preferred = navigator?.languages?.length ? navigator.languages : [navigator?.language];
  for (const tag of preferred) {
    const match = matchLocale(tag);
    if (match) return match;
  }
  return 'en';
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
  return format(Object.hasOwn(messages, message) ? messages[message] : message, values, locale);
}

function format(template: string, values: unknown[], language: Locale) {
  return template.replace(/\{(\d+)(?:\|([^|{}]*)\|([^|{}]*))?\}/g, (match, index, one, many) => {
    if (Number(index) >= values.length) return match;
    const value = values[Number(index)];
    return one === undefined ? String(value) : singular(Number(value), language) ? one : many;
  });
}

/** Copy that arrives with its own Korean and English text, such as a work profile from the server. */
export type Copy = { en: string; ko: string } & Partial<Record<string, string>>;

/**
 * Shows copy that carries its own Korean and English text in the active language. Other languages
 * use the table entry for the Korean text and fall back to the English text.
 */
export function localized(copy: Copy) {
  const own = copy[locale];
  if (typeof own === 'string') return own;
  const { messages } = languages[locale];
  return Object.hasOwn(messages, copy.ko) ? messages[copy.ko] : copy.en;
}

/**
 * Builds copy in every language from a Korean and an English template, for text such as metric
 * guides that is written next to the code that uses it. Values fill `{0}` as in `t`.
 */
export function inEveryLanguage(ko: string, en: string, ...values: unknown[]): Copy {
  const copy: Copy = { ko: format(ko, values, 'ko'), en: format(en, values, 'en') };
  for (const [id, { messages }] of Object.entries(languages))
    if (id !== 'ko' && id !== 'en' && Object.hasOwn(messages, ko)) copy[id] = format(messages[ko], values, id);
  return copy;
}
