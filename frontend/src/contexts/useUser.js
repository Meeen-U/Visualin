import { createContext, useContext } from 'react'

export const THEME_STORAGE_KEY = 'visualin_theme'

export const DEFAULT_USER_SETTINGS = Object.freeze({
  living_environment: '一人暮らし',
  page_size: 20,
  theme: 'light',
})

export const UserContext = createContext(null)

/**
 * ログイン中ユーザーのプロフィール・設定状態と更新操作を取得するフック
 */
export function useUser() {
  const context = useContext(UserContext)
  if (!context) {
    throw new Error('useUserはUserProviderの内側で使ってください')
  }
  return context
}
