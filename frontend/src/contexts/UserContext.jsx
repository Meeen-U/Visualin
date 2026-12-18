import { useState, useCallback, useEffect, useMemo, useRef } from 'react'
import {
  apiGet,
  apiPatch,
  apiPut,
  apiDelete,
  hasValidToken,
  saveToken,
  saveUserName,
  clearToken,
} from '../api/client'
import {
  UserContext,
  THEME_STORAGE_KEY,
  DEFAULT_USER_SETTINGS,
} from './useUser'

function normalizeTheme(theme) {
  return theme === 'dark' ? 'dark' : 'light'
}

function getStoredTheme() {
  try {
    return normalizeTheme(localStorage.getItem(THEME_STORAGE_KEY))
  } catch {
    return DEFAULT_USER_SETTINGS.theme
  }
}

function applyTheme(theme, { persist = true } = {}) {
  const normalized = normalizeTheme(theme)
  if (typeof document !== 'undefined') {
    document.documentElement.dataset.theme = normalized
  }
  try {
    if (persist) {
      localStorage.setItem(THEME_STORAGE_KEY, normalized)
    } else {
      localStorage.removeItem(THEME_STORAGE_KEY)
    }
  } catch {
    // localStorage が利用できない環境では無視する
  }
  return normalized
}

function normalizeSettings(rawSettings, fallbackTheme = DEFAULT_USER_SETTINGS.theme) {
  const source = rawSettings && typeof rawSettings === 'object' ? rawSettings : {}
  const livingEnvironment =
    typeof source.living_environment === 'string' && source.living_environment.trim()
      ? source.living_environment.trim()
      : DEFAULT_USER_SETTINGS.living_environment
  const parsedPageSize = Number(source.page_size)
  const pageSize =
    Number.isInteger(parsedPageSize) && parsedPageSize > 0
      ? parsedPageSize
      : DEFAULT_USER_SETTINGS.page_size
  const theme =
    source.theme === 'dark' || source.theme === 'light'
      ? source.theme
      : normalizeTheme(fallbackTheme)

  return {
    living_environment: livingEnvironment,
    page_size: pageSize,
    theme,
  }
}

function normalizeUser(rawUser) {
  if (!rawUser || typeof rawUser !== 'object') {
    return null
  }
  const settings = normalizeSettings(rawUser.settings)
  return {
    ...rawUser,
    settings,
  }
}

export function UserProvider({ children }) {
  const [user, setUser] = useState(null)
  const [settings, setSettings] = useState(() => ({
    ...DEFAULT_USER_SETTINGS,
    theme: hasValidToken() ? getStoredTheme() : DEFAULT_USER_SETTINGS.theme,
  }))
  const [isUserLoading, setIsUserLoading] = useState(() => hasValidToken())
  const requestIdRef = useRef(0)
  const sessionVersionRef = useRef(0)

  useEffect(() => {
    if (typeof document !== 'undefined') {
      document.documentElement.dataset.theme = normalizeTheme(settings.theme)
    }
  }, [settings.theme])

  const clearUser = useCallback(() => {
    sessionVersionRef.current += 1
    requestIdRef.current += 1
    setUser(null)
    setSettings({ ...DEFAULT_USER_SETTINGS })
    setIsUserLoading(false)
    applyTheme(DEFAULT_USER_SETTINGS.theme, { persist: false })
  }, [])

  useEffect(() => {
    if (!hasValidToken()) {
      return undefined
    }

    let cancelled = false
    const requestId = ++requestIdRef.current

    async function loadInitialUser() {
      try {
        const data = await apiGet('/api/users/me')
        if (cancelled || requestId !== requestIdRef.current) {
          return
        }
        const normalizedUser = normalizeUser(data)
        if (!normalizedUser) {
          return
        }
        setUser(normalizedUser)
        setSettings(normalizedUser.settings)
        saveUserName(normalizedUser.name || '')
        applyTheme(normalizedUser.settings.theme, { persist: true })
      } catch (err) {
        if (!cancelled && requestId === requestIdRef.current && err?.status === 401) {
          setUser(null)
          setSettings({ ...DEFAULT_USER_SETTINGS })
          applyTheme(DEFAULT_USER_SETTINGS.theme, { persist: false })
        }
      } finally {
        if (!cancelled && requestId === requestIdRef.current) {
          setIsUserLoading(false)
        }
      }
    }

    loadInitialUser()

    return () => {
      cancelled = true
    }
  }, [])

  const refreshUser = useCallback(async () => {
    if (!hasValidToken()) {
      clearUser()
      return null
    }

    const requestId = ++requestIdRef.current
    setIsUserLoading(true)

    try {
      const data = await apiGet('/api/users/me')
      if (requestId !== requestIdRef.current) {
        return null
      }
      const normalizedUser = normalizeUser(data)
      if (!normalizedUser) {
        return null
      }
      setUser(normalizedUser)
      setSettings(normalizedUser.settings)
      saveUserName(normalizedUser.name || '')
      applyTheme(normalizedUser.settings.theme, { persist: true })
      return normalizedUser
    } catch (err) {
      if (requestId === requestIdRef.current && err?.status === 401) {
        clearUser()
      }
      throw err
    } finally {
      if (requestId === requestIdRef.current) {
        setIsUserLoading(false)
      }
    }
  }, [clearUser])

  const updateProfile = useCallback(async (payload) => {
    const sessionVersion = sessionVersionRef.current
    const data = await apiPatch('/api/users/me', payload)
    if (sessionVersion !== sessionVersionRef.current) {
      return null
    }
    requestIdRef.current += 1
    setIsUserLoading(false)
    const normalizedUser = normalizeUser(data)
    if (normalizedUser) {
      setUser(normalizedUser)
      setSettings(normalizedUser.settings)
      saveUserName(normalizedUser.name || '')
      applyTheme(normalizedUser.settings.theme, { persist: true })
    }
    return normalizedUser || data
  }, [])

  const changePassword = useCallback(async (payload) => {
    const sessionVersion = sessionVersionRef.current
    const data = await apiPut('/api/users/me/password', payload)
    if (sessionVersion !== sessionVersionRef.current) {
      return null
    }
    if (data?.access_token) {
      saveToken(data.access_token)
    }
    return data
  }, [])

  const updateSettings = useCallback(async (payload) => {
    const sessionVersion = sessionVersionRef.current
    const data = await apiPatch('/api/users/me/settings', payload)
    if (sessionVersion !== sessionVersionRef.current) {
      return null
    }
    requestIdRef.current += 1
    setIsUserLoading(false)
    const normalizedSettings = normalizeSettings(data)
    setSettings(normalizedSettings)
    setUser((prev) => (prev ? { ...prev, settings: normalizedSettings } : prev))
    applyTheme(normalizedSettings.theme, { persist: true })
    return normalizedSettings
  }, [])

  const deleteAccount = useCallback(
    async (payloadOrPassword) => {
      const body =
        typeof payloadOrPassword === 'string'
          ? { current_password: payloadOrPassword }
          : payloadOrPassword
      const data = await apiDelete('/api/users/me', body)
      clearToken()
      clearUser()
      return data
    },
    [clearUser],
  )

  const value = useMemo(
    () => ({
      user,
      settings,
      isUserLoading,
      refreshUser,
      updateProfile,
      changePassword,
      updateSettings,
      deleteAccount,
      clearUser,
    }),
    [
      user,
      settings,
      isUserLoading,
      refreshUser,
      updateProfile,
      changePassword,
      updateSettings,
      deleteAccount,
      clearUser,
    ],
  )

  return <UserContext.Provider value={value}>{children}</UserContext.Provider>
}
