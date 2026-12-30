import { useCallback, useEffect, useState } from 'react';

const SETTINGS_KEY = 'eduassist_settings_v2';

export const DEFAULT_SETTINGS = {
  spacing: 'comfortable', // 'comfortable' | 'compact'
  fontSize: 'medium', // 'small' | 'medium' | 'large'
  language: 'auto', // 'auto' | 'en' | 'ta'
  saveHistory: true,
  enterToSend: true,
};

function loadSettings() {
  try {
    const raw = localStorage.getItem(SETTINGS_KEY);
    if (!raw) return DEFAULT_SETTINGS;
    const parsed = JSON.parse(raw);
    return {
      spacing: ['comfortable', 'compact'].includes(parsed?.spacing)
        ? parsed.spacing
        : DEFAULT_SETTINGS.spacing,
      fontSize: ['small', 'medium', 'large'].includes(parsed?.fontSize)
        ? parsed.fontSize
        : DEFAULT_SETTINGS.fontSize,
      language: ['auto', 'en', 'ta'].includes(parsed?.language)
        ? parsed.language
        : DEFAULT_SETTINGS.language,
      saveHistory:
        typeof parsed?.saveHistory === 'boolean'
          ? parsed.saveHistory
          : DEFAULT_SETTINGS.saveHistory,
      enterToSend:
        typeof parsed?.enterToSend === 'boolean'
          ? parsed.enterToSend
          : DEFAULT_SETTINGS.enterToSend,
    };
  } catch {
    return DEFAULT_SETTINGS;
  }
}

export function useSettings() {
  const [settings, setSettings] = useState(loadSettings);

  useEffect(() => {
    try {
      localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings));
    } catch {
      // Ignore quota errors
    }
  }, [settings]);

  const updateSetting = useCallback((key, value) => {
    setSettings((prev) => ({ ...prev, [key]: value }));
  }, []);

  return { settings, updateSetting };
}
