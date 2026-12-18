import { useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import Header from '../components/Header'
import PasswordInput from '../components/PasswordInput'
import { useConfirm } from '../contexts/useConfirm'
import { useToast } from '../contexts/useToast'
import { DEFAULT_USER_SETTINGS, useUser } from '../contexts/useUser'
import {
  PASSWORD_MIN_LENGTH,
  USERNAME_MAX_LENGTH,
  validateEmail,
  validatePassword,
  validatePasswordConfirm,
  validateUserName,
} from '../utils/validation'

const LIVING_ENVIRONMENT_OPTIONS = [
  '一人暮らし',
  'ファミリー世帯',
  'ペットあり',
]

const PAGE_SIZE_OPTIONS = [10, 20, 50]

const THEME_OPTIONS = [
  { value: 'light', label: 'ライトモード' },
  { value: 'dark', label: 'ダークモード' },
]

function resolveLivingEnvironment(value) {
  return LIVING_ENVIRONMENT_OPTIONS.includes(value)
    ? value
    : DEFAULT_USER_SETTINGS.living_environment
}

function resolvePageSize(value) {
  const parsed = Number(value)
  return PAGE_SIZE_OPTIONS.includes(parsed)
    ? parsed
    : DEFAULT_USER_SETTINGS.page_size
}

function resolveTheme(value) {
  return value === 'dark' ? 'dark' : 'light'
}

function ProfileSection({ user, updateProfile, showToast }) {
  const [name, setName] = useState(user?.name || '')
  const [email, setEmail] = useState(user?.email || '')
  const [fieldErrors, setFieldErrors] = useState({})
  const [submitError, setSubmitError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const isSubmittingRef = useRef(false)

  async function handleSubmit(e) {
    e.preventDefault()
    if (isSubmittingRef.current) return

    setSubmitError('')
    const nextErrors = {}
    const nameError = validateUserName(name)
    if (nameError) {
      nextErrors.name = nameError
    }
    const emailError = validateEmail(email)
    if (emailError) {
      nextErrors.email = emailError
    }

    if (Object.keys(nextErrors).length > 0) {
      setFieldErrors(nextErrors)
      return
    }

    setFieldErrors({})
    isSubmittingRef.current = true
    setIsSubmitting(true)

    try {
      const updated = await updateProfile({
        name: name.trim(),
        email: email.trim(),
      })
      if (updated) {
        setName(updated.name ?? name.trim())
        setEmail(updated.email ?? email.trim())
      }
      showToast('プロフィールを更新しました')
    } catch (err) {
      setSubmitError(err.message)
    } finally {
      isSubmittingRef.current = false
      setIsSubmitting(false)
    }
  }

  return (
    <section className="settings-section">
      <h2 className="settings-section-title">プロフィール設定</h2>
      <p className="settings-section-desc">
        表示されるユーザー名とログイン用のメールアドレスを変更できます。
      </p>

      <form onSubmit={handleSubmit} noValidate>
        <div className="form-group">
          <label htmlFor="settings-name">ユーザー名</label>
          <input
            id="settings-name"
            type="text"
            autoComplete="name"
            maxLength={USERNAME_MAX_LENGTH}
            className={fieldErrors.name ? 'input-error' : ''}
            value={name}
            disabled={isSubmitting}
            onChange={(e) => {
              setName(e.target.value)
              if (fieldErrors.name) {
                setFieldErrors((prev) => ({ ...prev, name: '' }))
              }
            }}
            required
          />
          {fieldErrors.name ? (
            <p className="form-error">{fieldErrors.name}</p>
          ) : null}
        </div>

        <div className="form-group">
          <label htmlFor="settings-email">メールアドレス</label>
          <input
            id="settings-email"
            type="email"
            autoComplete="email"
            placeholder="example@email.com"
            className={fieldErrors.email ? 'input-error' : ''}
            value={email}
            disabled={isSubmitting}
            onChange={(e) => {
              setEmail(e.target.value)
              if (fieldErrors.email) {
                setFieldErrors((prev) => ({ ...prev, email: '' }))
              }
            }}
            required
          />
          {fieldErrors.email ? (
            <p className="form-error">{fieldErrors.email}</p>
          ) : null}
        </div>

        {submitError ? <p className="form-error">{submitError}</p> : null}

        <div className="settings-actions">
          <button type="submit" className="btn" disabled={isSubmitting}>
            {isSubmitting ? '保存中...' : 'プロフィールを保存'}
          </button>
        </div>
      </form>
    </section>
  )
}

function AppSettingsSection({ settings, updateSettings, showToast }) {
  const [livingEnvironment, setLivingEnvironment] = useState(() =>
    resolveLivingEnvironment(settings?.living_environment),
  )
  const [pageSize, setPageSize] = useState(() =>
    resolvePageSize(settings?.page_size),
  )
  const [theme, setTheme] = useState(() => resolveTheme(settings?.theme))
  const [submitError, setSubmitError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const isSubmittingRef = useRef(false)

  async function handleSubmit(e) {
    e.preventDefault()
    if (isSubmittingRef.current) return

    setSubmitError('')
    isSubmittingRef.current = true
    setIsSubmitting(true)

    try {
      const updated = await updateSettings({
        living_environment: resolveLivingEnvironment(livingEnvironment),
        page_size: resolvePageSize(pageSize),
        theme: resolveTheme(theme),
      })
      if (updated) {
        setLivingEnvironment(resolveLivingEnvironment(updated.living_environment))
        setPageSize(resolvePageSize(updated.page_size))
        setTheme(resolveTheme(updated.theme))
      }
      showToast('アプリ設定を保存しました')
    } catch (err) {
      setSubmitError(err.message)
    } finally {
      isSubmittingRef.current = false
      setIsSubmitting(false)
    }
  }

  return (
    <section className="settings-section">
      <h2 className="settings-section-title">アプリ設定</h2>
      <p className="settings-section-desc">
        AI提案の初期住環境・一覧の表示件数・画面テーマを変更できます。
      </p>

      <form onSubmit={handleSubmit} noValidate>
        <div className="form-group">
          <label htmlFor="settings-living-environment">デフォルト住環境</label>
          <select
            id="settings-living-environment"
            value={livingEnvironment}
            disabled={isSubmitting}
            onChange={(e) => setLivingEnvironment(e.target.value)}
          >
            {LIVING_ENVIRONMENT_OPTIONS.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        </div>

        <div className="form-group">
          <label htmlFor="settings-page-size">1ページの表示件数</label>
          <select
            id="settings-page-size"
            value={pageSize}
            disabled={isSubmitting}
            onChange={(e) => setPageSize(Number(e.target.value))}
          >
            {PAGE_SIZE_OPTIONS.map((size) => (
              <option key={size} value={size}>
                {size}件
              </option>
            ))}
          </select>
        </div>

        <div className="form-group">
          <label htmlFor="settings-theme">テーマ</label>
          <select
            id="settings-theme"
            value={theme}
            disabled={isSubmitting}
            onChange={(e) => setTheme(e.target.value)}
          >
            {THEME_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        {submitError ? <p className="form-error">{submitError}</p> : null}

        <div className="settings-actions">
          <button type="submit" className="btn" disabled={isSubmitting}>
            {isSubmitting ? '保存中...' : 'アプリ設定を保存'}
          </button>
        </div>
      </form>
    </section>
  )
}

function PasswordSection({ changePassword, showToast }) {
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [newPasswordConfirm, setNewPasswordConfirm] = useState('')
  const [fieldErrors, setFieldErrors] = useState({})
  const [submitError, setSubmitError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const isSubmittingRef = useRef(false)

  async function handleSubmit(e) {
    e.preventDefault()
    if (isSubmittingRef.current) return

    setSubmitError('')
    const nextErrors = {}

    if (!currentPassword) {
      nextErrors.currentPassword = '現在のパスワードを入力してください'
    }

    const newPasswordError = validatePassword(newPassword, {
      label: '新しいパスワード',
    })
    if (newPasswordError) {
      nextErrors.newPassword = newPasswordError
    }

    const confirmError = validatePasswordConfirm(
      newPassword,
      newPasswordConfirm,
      { label: '新しいパスワード' },
    )
    if (confirmError) {
      nextErrors.newPasswordConfirm = confirmError
    }

    if (Object.keys(nextErrors).length > 0) {
      setFieldErrors(nextErrors)
      return
    }

    setFieldErrors({})
    isSubmittingRef.current = true
    setIsSubmitting(true)

    try {
      await changePassword({
        current_password: currentPassword,
        new_password: newPassword,
        new_password_confirm: newPasswordConfirm,
      })
      setCurrentPassword('')
      setNewPassword('')
      setNewPasswordConfirm('')
      showToast('パスワードを変更しました')
    } catch (err) {
      setSubmitError(err.message)
    } finally {
      isSubmittingRef.current = false
      setIsSubmitting(false)
    }
  }

  return (
    <section className="settings-section">
      <h2 className="settings-section-title">パスワード変更</h2>
      <p className="settings-section-desc">
        セキュリティ維持のため、現在のパスワードと新しいパスワードを入力してください。
      </p>

      <form onSubmit={handleSubmit} noValidate>
        <div className="form-group">
          <label htmlFor="settings-current-password">現在のパスワード</label>
          <PasswordInput
            id="settings-current-password"
            autoComplete="current-password"
            placeholder="現在のパスワード"
            className={fieldErrors.currentPassword ? 'input-error' : ''}
            value={currentPassword}
            disabled={isSubmitting}
            onChange={(e) => {
              setCurrentPassword(e.target.value)
              if (fieldErrors.currentPassword) {
                setFieldErrors((prev) => ({ ...prev, currentPassword: '' }))
              }
            }}
            required
          />
          {fieldErrors.currentPassword ? (
            <p className="form-error">{fieldErrors.currentPassword}</p>
          ) : null}
        </div>

        <div className="form-group">
          <label htmlFor="settings-new-password">新しいパスワード</label>
          <PasswordInput
            id="settings-new-password"
            autoComplete="new-password"
            placeholder={`${PASSWORD_MIN_LENGTH}文字以上`}
            minLength={PASSWORD_MIN_LENGTH}
            className={fieldErrors.newPassword ? 'input-error' : ''}
            value={newPassword}
            disabled={isSubmitting}
            onChange={(e) => {
              setNewPassword(e.target.value)
              if (fieldErrors.newPassword) {
                setFieldErrors((prev) => ({ ...prev, newPassword: '' }))
              }
            }}
            required
          />
          {fieldErrors.newPassword ? (
            <p className="form-error">{fieldErrors.newPassword}</p>
          ) : null}
        </div>

        <div className="form-group">
          <label htmlFor="settings-new-password-confirm">
            新しいパスワード（確認用）
          </label>
          <PasswordInput
            id="settings-new-password-confirm"
            autoComplete="new-password"
            placeholder="もう一度入力してください"
            minLength={PASSWORD_MIN_LENGTH}
            className={fieldErrors.newPasswordConfirm ? 'input-error' : ''}
            value={newPasswordConfirm}
            disabled={isSubmitting}
            onChange={(e) => {
              setNewPasswordConfirm(e.target.value)
              if (fieldErrors.newPasswordConfirm) {
                setFieldErrors((prev) => ({ ...prev, newPasswordConfirm: '' }))
              }
            }}
            required
          />
          {fieldErrors.newPasswordConfirm ? (
            <p className="form-error">{fieldErrors.newPasswordConfirm}</p>
          ) : null}
        </div>

        {submitError ? <p className="form-error">{submitError}</p> : null}

        <div className="settings-actions">
          <button type="submit" className="btn" disabled={isSubmitting}>
            {isSubmitting ? '変更中...' : 'パスワードを変更'}
          </button>
        </div>
      </form>
    </section>
  )
}

function AccountDeleteSection({
  deleteAccount,
  showConfirm,
  showToast,
  navigate,
}) {
  const [currentPassword, setCurrentPassword] = useState('')
  const [fieldError, setFieldError] = useState('')
  const [submitError, setSubmitError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const isSubmittingRef = useRef(false)

  async function handleSubmit(e) {
    e.preventDefault()
    if (isSubmittingRef.current) return

    setSubmitError('')
    if (!currentPassword) {
      setFieldError('現在のパスワードを入力してください')
      return
    }

    setFieldError('')
    isSubmittingRef.current = true
    setIsSubmitting(true)

    try {
      const confirmed = await showConfirm(
        '本当にアカウントを削除しますか？登録済みの家事・消耗品・履歴・AIチャット履歴などのデータはすべて削除され、元に戻せません。',
      )
      if (!confirmed) {
        return
      }

      await deleteAccount(currentPassword)
      showToast('アカウントを削除しました')
      navigate('/login', { replace: true })
    } catch (err) {
      setSubmitError(err.message)
    } finally {
      isSubmittingRef.current = false
      setIsSubmitting(false)
    }
  }

  return (
    <section className="settings-section danger-zone">
      <h2 className="settings-section-title">アカウント削除（退会）</h2>
      <p className="danger-warning">
        アカウントを削除すると、ユーザー情報・登録した家事タスク・消耗品・実行履歴・AIチャット履歴などすべてのデータが完全に削除されます。この操作は取り消せません。
      </p>

      <form onSubmit={handleSubmit} noValidate>
        <div className="form-group">
          <label htmlFor="settings-delete-password">現在のパスワード</label>
          <PasswordInput
            id="settings-delete-password"
            autoComplete="current-password"
            placeholder="本人確認のため現在のパスワードを入力"
            className={fieldError ? 'input-error' : ''}
            value={currentPassword}
            disabled={isSubmitting}
            onChange={(e) => {
              setCurrentPassword(e.target.value)
              if (fieldError) {
                setFieldError('')
              }
            }}
            required
          />
          {fieldError ? <p className="form-error">{fieldError}</p> : null}
        </div>

        {submitError ? <p className="form-error">{submitError}</p> : null}

        <div className="settings-actions">
          <button
            type="submit"
            className="btn btn-danger"
            disabled={isSubmitting}
          >
            {isSubmitting ? '削除中...' : 'アカウントを削除する'}
          </button>
        </div>
      </form>
    </section>
  )
}

function Settings() {
  const navigate = useNavigate()
  const showToast = useToast()
  const showConfirm = useConfirm()
  const {
    user,
    settings,
    isUserLoading,
    refreshUser,
    updateProfile,
    changePassword,
    updateSettings,
    deleteAccount,
  } = useUser()

  const [loadError, setLoadError] = useState('')
  const [isRetrying, setIsRetrying] = useState(false)
  const isRetryingRef = useRef(false)

  async function handleRetryLoad() {
    if (isRetryingRef.current) return
    isRetryingRef.current = true
    setIsRetrying(true)
    setLoadError('')
    try {
      await refreshUser()
    } catch (err) {
      setLoadError(err.message)
    } finally {
      isRetryingRef.current = false
      setIsRetrying(false)
    }
  }

  return (
    <div className="container">
      <Header title="設定" backTo="/home" backLabel="＜ ホームに戻る" />
      <div className="content">
        <div className="settings-sheet">
          {isUserLoading && !user ? (
            <section className="settings-section">
              <p className="settings-section-desc">設定を読み込み中...</p>
            </section>
          ) : !user ? (
            <section className="settings-section">
              <h2 className="settings-section-title">
                設定の読み込みに失敗しました
              </h2>
              <p className="settings-section-desc">
                {loadError ||
                  'ユーザー情報を取得できませんでした。通信環境をご確認のうえ再度お試しください。'}
              </p>
              <div className="settings-actions">
                <button
                  type="button"
                  className="btn"
                  disabled={isRetrying}
                  onClick={handleRetryLoad}
                >
                  {isRetrying ? '再読み込み中...' : '再読み込み'}
                </button>
              </div>
            </section>
          ) : (
            <>
              <ProfileSection
                key={`profile-${user.user_id}`}
                user={user}
                updateProfile={updateProfile}
                showToast={showToast}
              />
              <AppSettingsSection
                key={`settings-${user.user_id}`}
                settings={settings}
                updateSettings={updateSettings}
                showToast={showToast}
              />
              <PasswordSection
                changePassword={changePassword}
                showToast={showToast}
              />
              <AccountDeleteSection
                deleteAccount={deleteAccount}
                showConfirm={showConfirm}
                showToast={showToast}
                navigate={navigate}
              />
            </>
          )}
        </div>
      </div>
    </div>
  )
}

export default Settings
