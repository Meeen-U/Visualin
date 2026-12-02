import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams, Link } from 'react-router-dom'
import Header from '../components/Header'
import PasswordInput from '../components/PasswordInput'
import { apiPost } from '../api/client'
import { useToast } from '../contexts/useToast'
import {
  PASSWORD_MIN_LENGTH,
  validateEmail,
  validatePassword,
  validatePasswordConfirm,
} from '../utils/validation'

function PasswordReset() {
  const navigate = useNavigate()
  const showToast = useToast()
  const [searchParams] = useSearchParams()
  const queryToken = (searchParams.get('token') || '').trim()

  // URLクエリから取得したトークンを初期値としてstateへ保持し、アドレスバーからは除去する
  const [resetToken, setResetToken] = useState(queryToken)

  // Step 1: リセット申請フォーム
  const [email, setEmail] = useState('')
  const [requestNotice, setRequestNotice] = useState('')

  // Step 2: パスワード再設定フォーム
  const [newPassword, setNewPassword] = useState('')
  const [newPasswordConfirm, setNewPasswordConfirm] = useState('')

  const [errorMessage, setErrorMessage] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  useEffect(() => {
    if (queryToken && typeof window !== 'undefined' && window.location.search) {
      window.history.replaceState({}, '', window.location.pathname)
    }
  }, [queryToken])

  const isConfirmMode = Boolean(resetToken)

  function handleBackToRequest() {
    setResetToken('')
    setNewPassword('')
    setNewPasswordConfirm('')
    setErrorMessage('')
    setRequestNotice('')
  }

  async function handleRequestReset(e) {
    e.preventDefault()
    setErrorMessage('')
    setRequestNotice('')

    const emailError = validateEmail(email)
    if (emailError) {
      setErrorMessage(emailError)
      return
    }

    setIsSubmitting(true)

    try {
      const data = await apiPost('/api/auth/password-reset/request', {
        email: email.trim(),
      })
      setRequestNotice(
        data?.message || '登録されている場合は再設定用の案内を送信しました'
      )
      setEmail('')
    } catch (err) {
      setErrorMessage(err.message)
    } finally {
      setIsSubmitting(false)
    }
  }

  async function handleConfirmReset(e) {
    e.preventDefault()
    setErrorMessage('')

    const passwordError = validatePassword(newPassword, { label: '新しいパスワード' })
    if (passwordError) {
      setErrorMessage(passwordError)
      return
    }

    const confirmError = validatePasswordConfirm(newPassword, newPasswordConfirm, {
      label: '新しいパスワード',
    })
    if (confirmError) {
      setErrorMessage(confirmError)
      return
    }

    setIsSubmitting(true)

    try {
      const data = await apiPost('/api/auth/password-reset/confirm', {
        token: resetToken,
        new_password: newPassword,
        new_password_confirm: newPasswordConfirm,
      })
      showToast(data?.message || 'パスワードを再設定しました')
      navigate('/login')
    } catch (err) {
      setErrorMessage(err.message)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="container">
      <Header title="びじゅありん" />
      <div className="content">
        <div className="auth-sheet">
          <h2 className="auth-title">
            {isConfirmMode ? '新しいパスワードの設定' : 'パスワードリセット'}
          </h2>

          {isConfirmMode ? (
            <>
              <p className="auth-lead">
                新しいパスワードを入力してください。再設定リンクは発行から10分間・1回限り有効です。
              </p>

              <form onSubmit={handleConfirmReset} noValidate>
                <div className="form-group">
                  <label>新しいパスワード</label>
                  <PasswordInput
                    autoComplete="new-password"
                    placeholder={`${PASSWORD_MIN_LENGTH}文字以上`}
                    minLength={PASSWORD_MIN_LENGTH}
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    required
                  />
                </div>
                <div className="form-group">
                  <label>新しいパスワード（確認用）</label>
                  <PasswordInput
                    autoComplete="new-password"
                    placeholder="もう一度入力してください"
                    minLength={PASSWORD_MIN_LENGTH}
                    value={newPasswordConfirm}
                    onChange={(e) => setNewPasswordConfirm(e.target.value)}
                    required
                  />
                </div>

                {errorMessage ? (
                  <p className="text-alert" style={{ fontSize: '0.9rem', margin: '0 0 14px' }}>
                    {errorMessage}
                  </p>
                ) : null}

                <button type="submit" className="btn" disabled={isSubmitting}>
                  {isSubmitting ? '設定中...' : 'パスワードを再設定する'}
                </button>
              </form>

              <div className="auth-links">
                <button
                  type="button"
                  className="link-text"
                  onClick={handleBackToRequest}
                  style={{ background: 'none', border: 'none', cursor: 'pointer', padding: 0 }}
                >
                  再設定リンクを再申請する
                </button>
                <Link to="/login" className="link-text">
                  ログイン画面に戻る
                </Link>
              </div>
            </>
          ) : (
            <>
              <p className="auth-lead">
                登録しているメールアドレスを入力してください。パスワード再設定用のリンクを送信します（有効期限：10分）。
              </p>

              {requestNotice ? (
                <div
                  role="status"
                  style={{
                    backgroundColor: '#f0f7f4',
                    border: '1px solid #b7d7c8',
                    borderRadius: '8px',
                    padding: '12px 14px',
                    marginBottom: '16px',
                    fontSize: '0.9rem',
                    lineHeight: 1.6,
                  }}
                >
                  <p style={{ margin: '0 0 6px', fontWeight: 'bold' }}>{requestNotice}</p>
                  <p style={{ margin: 0 }}>
                    メール内のリンクは10分間・1回限り有効です。届かない場合は入力内容を確認のうえ再度お試しください。
                  </p>
                </div>
              ) : null}

              <form onSubmit={handleRequestReset} noValidate>
                <div className="form-group">
                  <label>メールアドレス</label>
                  <input
                    type="email"
                    autoComplete="email"
                    placeholder="example@email.com"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                  />
                </div>

                {errorMessage ? (
                  <p className="text-alert" style={{ fontSize: '0.9rem', margin: '0 0 14px' }}>
                    {errorMessage}
                  </p>
                ) : null}

                <button type="submit" className="btn" disabled={isSubmitting}>
                  {isSubmitting ? '送信中...' : '再設定リンクを送信する'}
                </button>
              </form>

              <div className="auth-links">
                <Link to="/login" className="link-text">
                  ログイン画面に戻る
                </Link>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}

export default PasswordReset
