import { useState } from 'react'

function PasswordInput({ className = '', ...inputProps }) {
  const [visible, setVisible] = useState(false)
  const inputClassName = ['password-input', className].filter(Boolean).join(' ')

  return (
    <div className="password-input-wrap">
      <input
        {...inputProps}
        type={visible ? 'text' : 'password'}
        className={inputClassName}
      />
      <button
        type="button"
        className="password-toggle-btn"
        aria-label={visible ? 'パスワードを隠す' : 'パスワードを表示'}
        aria-pressed={visible}
        onClick={() => setVisible((prev) => !prev)}
      >
        {visible ? '隠す' : '表示'}
      </button>
    </div>
  )
}

export default PasswordInput
