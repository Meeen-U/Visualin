import { useState, useCallback, useRef, useEffect } from 'react'
import { ToastContext } from './useToast'

/**
 * アプリ全体をこのProviderで囲むことで、
 * どのページからでも showToast('メッセージ') や
 * showToast('メッセージ', { actionLabel: '元に戻す', onAction }) を呼び出せるようになる
 */
export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([])
  const nextId = useRef(0)
  const timersRef = useRef(new Map())
  const runningActionIdsRef = useRef(new Set())

  const clearToastTimer = useCallback((id) => {
    const timerId = timersRef.current.get(id)
    if (timerId !== undefined) {
      clearTimeout(timerId)
      timersRef.current.delete(id)
    }
  }, [])

  const dismissToast = useCallback((id) => {
    clearToastTimer(id)
    runningActionIdsRef.current.delete(id)
    setToasts((prev) => prev.filter((t) => t.id !== id))
  }, [clearToastTimer])

  useEffect(() => {
    const timers = timersRef.current
    return () => {
      timers.forEach((timerId) => clearTimeout(timerId))
      timers.clear()
    }
  }, [])

  const showToast = useCallback((message, options = {}) => {
    const id = nextId.current++
    const { actionLabel, onAction } = options
    const hasAction = Boolean(actionLabel && typeof onAction === 'function')
    const duration = typeof options.duration === 'number'
      ? options.duration
      : (hasAction ? 5000 : 3000)

    setToasts((prev) => [
      ...prev,
      {
        id,
        message,
        actionLabel: hasAction ? actionLabel : null,
        onAction: hasAction ? onAction : null,
        duration,
        isRunning: false,
      },
    ])

    const timerId = setTimeout(() => {
      dismissToast(id)
    }, duration)
    timersRef.current.set(id, timerId)
  }, [dismissToast])

  const handleActionClick = useCallback(async (toast) => {
    if (!toast.onAction || runningActionIdsRef.current.has(toast.id)) return
    runningActionIdsRef.current.add(toast.id)
    clearToastTimer(toast.id)
    setToasts((prev) =>
      prev.map((t) => (t.id === toast.id ? { ...t, isRunning: true } : t))
    )
    try {
      await toast.onAction()
    } finally {
      dismissToast(toast.id)
    }
  }, [clearToastTimer, dismissToast])

  return (
    <ToastContext.Provider value={showToast}>
      {children}
      <div id="toast-container">
        {toasts.map((t) => (
          <div
            key={t.id}
            className={`toast-msg${t.isRunning ? ' is-running' : ''}`}
            style={{ '--toast-hide-delay': `${Math.max(0, t.duration - 300)}ms` }}
          >
            <span className="toast-text">{t.message}</span>
            {t.actionLabel && (
              <button
                type="button"
                className="toast-action-btn"
                disabled={t.isRunning}
                onClick={() => handleActionClick(t)}
              >
                {t.actionLabel}
              </button>
            )}
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  )
}