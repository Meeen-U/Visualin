export const USERNAME_MAX_LENGTH = 50
export const PASSWORD_MIN_LENGTH = 8
export const PASSWORD_MAX_BYTES = 72

export const CATEGORY_MAX_LENGTH = 50
export const TASK_TITLE_MAX_LENGTH = 100
export const TASK_DESCRIPTION_MAX_LENGTH = 1000
export const TASK_FREQUENCY_MIN = 1
export const TASK_FREQUENCY_MAX = 3650

export const ITEM_NAME_MAX_LENGTH = 100
export const ITEM_STOCK_MIN = 0
export const ITEM_STOCK_MAX = 9999
export const ITEM_RESTOCK_QUANTITY_MIN = 1
export const ITEM_PURCHASE_CYCLE_MIN = 1
export const ITEM_PURCHASE_CYCLE_MAX = 3650

export const ITEM_RESTOCK_QUANTITY_PRESETS = [
  { label: '+1', quantity: 1 },
  { label: '+2', quantity: 2 },
  { label: '+3', quantity: 3 },
]

export const TASK_FREQUENCY_PRESETS = [
  { label: '毎日(1)', days: 1 },
  { label: '3日', days: 3 },
  { label: '毎週(7)', days: 7 },
  { label: '隔週(14)', days: 14 },
  { label: '毎月(30)', days: 30 },
]

export const TASK_DUE_DATE_PRESETS = [
  { label: '今日', offsetDays: 0 },
  { label: '明日', offsetDays: 1 },
  { label: '1週間後', offsetDays: 7 },
]

export const TASK_WEEKDAY_OPTIONS = [
  { value: 0, label: '月' },
  { value: 1, label: '火' },
  { value: 2, label: '水' },
  { value: 3, label: '木' },
  { value: 4, label: '金' },
  { value: 5, label: '土' },
  { value: 6, label: '日' },
]

const TASK_WEEKDAY_LABELS = Object.fromEntries(
  TASK_WEEKDAY_OPTIONS.map((option) => [option.value, option.label])
)

function normalizeRepeatWeekdays(rawWeekdays) {
  if (!Array.isArray(rawWeekdays)) {
    return []
  }

  const validDays = new Set()
  for (const day of rawWeekdays) {
    if (typeof day === 'boolean' || day === null || day === '') {
      continue
    }
    const parsed = Number(day)
    if (Number.isInteger(parsed) && parsed >= 0 && parsed <= 6) {
      validDays.add(parsed)
    }
  }

  return Array.from(validDays).sort((a, b) => a - b)
}

/**
 * タスクの繰り返し設定を表示用ラベルに変換する。
 */
export function formatTaskSchedule(task) {
  if (task?.repeat_type === 'weekly_days' && Array.isArray(task.repeat_weekdays)) {
    const weekdays = normalizeRepeatWeekdays(task.repeat_weekdays)
    if (weekdays.length > 0) {
      const labels = weekdays.map((day) => TASK_WEEKDAY_LABELS[day]).filter(Boolean)
      return `毎週 ${labels.join('・')}`
    }
  }
  return `${task?.frequency_days}日おき`
}

/**
 * 今日から offsetDays 日後の日付をローカル時刻基準の YYYY-MM-DD 形式で返す。
 */
export function getOffsetDateString(offsetDays = 0) {
  const date = new Date()
  date.setDate(date.getDate() + offsetDays)
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

/**
 * メールアドレスの形式をチェックし、不備があれば日本語のエラーメッセージを返す。
 * 問題なければ空文字を返す。
 */
export function validateEmail(rawEmail) {
  const email = (rawEmail ?? '').trim()
  if (!email) {
    return 'メールアドレスを入力してください'
  }
  if (!email.includes('@')) {
    return 'メールアドレスの形式が正しくありません。「@」を含めて入力してください（例: example@email.com）'
  }

  const parts = email.split('@')
  if (parts.length !== 2 || !parts[0]) {
    return 'メールアドレスの形式が正しくありません。正しいメールアドレスを入力してください（例: example@email.com）'
  }

  const domain = parts[1]
  if (!domain.includes('.') || domain.startsWith('.') || domain.endsWith('.')) {
    return 'メールアドレスの形式が正しくありません。「@」の後に「.com」などのドメインを含めて入力してください（例: example@email.com）'
  }

  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    return 'メールアドレスの形式が正しくありません。空白を含めずに入力してください（例: example@email.com）'
  }

  return ''
}

function hasControlChars(value) {
  for (let i = 0; i < value.length; i += 1) {
    const code = value.charCodeAt(i)
    if (code < 32 || code === 127) {
      return true
    }
  }
  return false
}

/**
 * ユーザー名の入力有無・文字数・制御文字をチェックし、不備があれば日本語のエラーメッセージを返す。
 * 問題なければ空文字を返す。
 */
export function validateUserName(rawName) {
  const name = String(rawName ?? '').trim()
  if (!name) {
    return 'ユーザー名を入力してください'
  }
  if (name.length > USERNAME_MAX_LENGTH) {
    return `ユーザー名は${USERNAME_MAX_LENGTH}文字以内で入力してください`
  }
  if (hasControlChars(name)) {
    return 'ユーザー名に改行や制御文字は使用できません'
  }
  return ''
}

/**
 * パスワードの文字数・バイト数・制御文字をチェックし、不備があれば日本語のエラーメッセージを返す。
 */
export function validatePassword(rawPassword, { label = 'パスワード' } = {}) {
  const password = rawPassword ?? ''
  if (!password) {
    return `${label}を入力してください`
  }
  if (hasControlChars(password)) {
    return `${label}に改行や制御文字は使用できません`
  }
  if (password.length < PASSWORD_MIN_LENGTH) {
    return `${label}は${PASSWORD_MIN_LENGTH}文字以上で入力してください`
  }
  const byteLength = new TextEncoder().encode(password).length
  if (byteLength > PASSWORD_MAX_BYTES) {
    return `${label}は${PASSWORD_MAX_BYTES}バイト以内（半角${PASSWORD_MAX_BYTES}文字以内）で入力してください`
  }
  return ''
}

/**
 * 確認用パスワードの入力有無と一致をチェックし、不備があれば日本語のエラーメッセージを返す。
 */
export function validatePasswordConfirm(
  rawPassword,
  rawConfirm,
  { label = 'パスワード' } = {}
) {
  const confirm = rawConfirm ?? ''
  if (!confirm) {
    return `確認用の${label}を入力してください`
  }
  if ((rawPassword ?? '') !== confirm) {
    return `${label}が一致しません`
  }
  return ''
}

function hasMultilineControlChars(value) {
  for (let i = 0; i < value.length; i += 1) {
    const code = value.charCodeAt(i)
    if ((code < 32 && code !== 9 && code !== 10 && code !== 13) || code === 127) {
      return true
    }
  }
  return false
}

function isValidIsoDate(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    return false
  }
  const [year, month, day] = value.split('-').map(Number)
  const date = new Date(year, month - 1, day)
  return (
    date.getFullYear() === year &&
    date.getMonth() === month - 1 &&
    date.getDate() === day
  )
}

function parseBoundedInteger(rawValue, { min, max, label, required }) {
  const trimmed = String(rawValue ?? '').trim()
  if (!trimmed) {
    return {
      value: null,
      error: required ? `${label}を入力してください` : '',
    }
  }

  if (!/^-?\d+$/.test(trimmed)) {
    return {
      value: null,
      error: `${label}は${min}〜${max}の整数で入力してください`,
    }
  }

  const parsed = Number(trimmed)
  if (!Number.isSafeInteger(parsed) || parsed < min || parsed > max) {
    return {
      value: null,
      error: `${label}は${min}〜${max}の整数で入力してください`,
    }
  }

  return { value: parsed, error: '' }
}

/**
 * タスク登録・編集フォームの入力値を検証する。
 * errors（項目別エラー）と、エラーがない場合に送信用の payload を返す。
 */
export function validateTaskForm({
  title,
  category,
  description,
  dueDate,
  frequency,
  repeatType = 'interval_days',
  repeatWeekdays = [],
}) {
  const errors = {}

  const trimmedTitle = String(title ?? '').trim()
  if (!trimmedTitle) {
    errors.title = '家事の名前を入力してください'
  } else if (trimmedTitle.length > TASK_TITLE_MAX_LENGTH) {
    errors.title = `家事の名前は${TASK_TITLE_MAX_LENGTH}文字以内で入力してください`
  } else if (hasControlChars(trimmedTitle)) {
    errors.title = '家事の名前に改行や制御文字は使用できません'
  }

  const trimmedCategory = String(category ?? '').trim()
  if (trimmedCategory.length > CATEGORY_MAX_LENGTH) {
    errors.category = `カテゴリは${CATEGORY_MAX_LENGTH}文字以内で入力してください`
  } else if (hasControlChars(trimmedCategory)) {
    errors.category = 'カテゴリに改行や制御文字は使用できません'
  }

  const trimmedDescription = String(description ?? '').trim()
  if (trimmedDescription.length > TASK_DESCRIPTION_MAX_LENGTH) {
    errors.description = `説明は${TASK_DESCRIPTION_MAX_LENGTH}文字以内で入力してください`
  } else if (hasMultilineControlChars(trimmedDescription)) {
    errors.description = '説明に使用できない制御文字が含まれています'
  }

  const trimmedDueDate = String(dueDate ?? '').trim()
  if (trimmedDueDate && !isValidIsoDate(trimmedDueDate)) {
    errors.dueDate = '次回予定日は正しい日付形式で入力してください'
  }

  const normalizedRepeatType = repeatType === 'weekly_days' ? 'weekly_days' : 'interval_days'
  let frequencyDays = null
  let normalizedWeekdays = []

  if (normalizedRepeatType === 'weekly_days') {
    normalizedWeekdays = normalizeRepeatWeekdays(repeatWeekdays)
    if (normalizedWeekdays.length === 0) {
      errors.repeatWeekdays = '曜日を1つ以上選択してください'
    }
    const parsedFallbackFrequency = parseBoundedInteger(frequency, {
      min: TASK_FREQUENCY_MIN,
      max: TASK_FREQUENCY_MAX,
      label: '繰り返し間隔',
      required: false,
    })
    frequencyDays =
      !parsedFallbackFrequency.error && parsedFallbackFrequency.value != null
        ? parsedFallbackFrequency.value
        : 7
  } else {
    const parsedFrequency = parseBoundedInteger(frequency, {
      min: TASK_FREQUENCY_MIN,
      max: TASK_FREQUENCY_MAX,
      label: '繰り返し間隔',
      required: true,
    })
    if (parsedFrequency.error) {
      errors.frequency = parsedFrequency.error
    } else {
      frequencyDays = parsedFrequency.value
    }
  }

  if (Object.keys(errors).length > 0) {
    return { errors, payload: null }
  }

  return {
    errors,
    payload: {
      title: trimmedTitle,
      category: trimmedCategory || null,
      next_due_date: trimmedDueDate || null,
      repeat_type: normalizedRepeatType,
      repeat_weekdays: normalizedWeekdays,
      frequency_days: frequencyDays,
      description: trimmedDescription || null,
    },
  }
}

/**
 * 消耗品登録・編集フォームの入力値を検証する。
 * errors（項目別エラー）と、エラーがない場合に送信用の payload を返す。
 */
export function validateItemForm({
  name,
  currentStock,
  alertThreshold,
  purchaseCycle,
  category,
}) {
  const errors = {}

  const trimmedName = String(name ?? '').trim()
  if (!trimmedName) {
    errors.name = '消耗品の名前を入力してください'
  } else if (trimmedName.length > ITEM_NAME_MAX_LENGTH) {
    errors.name = `消耗品の名前は${ITEM_NAME_MAX_LENGTH}文字以内で入力してください`
  } else if (hasControlChars(trimmedName)) {
    errors.name = '消耗品の名称に改行や制御文字は使用できません'
  }

  const parsedStock = parseBoundedInteger(currentStock, {
    min: ITEM_STOCK_MIN,
    max: ITEM_STOCK_MAX,
    label: '現在の残量',
    required: true,
  })
  if (parsedStock.error) {
    errors.currentStock = parsedStock.error
  }

  const parsedThreshold = parseBoundedInteger(alertThreshold, {
    min: ITEM_STOCK_MIN,
    max: ITEM_STOCK_MAX,
    label: 'アラートの残量目安',
    required: true,
  })
  if (parsedThreshold.error) {
    errors.alertThreshold = parsedThreshold.error
  }

  const parsedCycle = parseBoundedInteger(purchaseCycle, {
    min: ITEM_PURCHASE_CYCLE_MIN,
    max: ITEM_PURCHASE_CYCLE_MAX,
    label: '購入サイクル',
    required: false,
  })
  if (parsedCycle.error) {
    errors.purchaseCycle = parsedCycle.error
  }

  const trimmedCategory = String(category ?? '').trim()
  if (trimmedCategory.length > CATEGORY_MAX_LENGTH) {
    errors.category = `カテゴリは${CATEGORY_MAX_LENGTH}文字以内で入力してください`
  } else if (hasControlChars(trimmedCategory)) {
    errors.category = 'カテゴリに改行や制御文字は使用できません'
  }

  if (Object.keys(errors).length > 0) {
    return { errors, payload: null }
  }

  return {
    errors,
    payload: {
      name: trimmedName,
      current_stock: parsedStock.value,
      alert_threshold: parsedThreshold.value,
      purchase_cycle: parsedCycle.value,
      category: trimmedCategory || null,
    },
  }
}

/**
 * 補充数量の入力値を検証する。
 * 問題なければ { error: '', value }、不備があれば { error, value: null } を返す。
 */
export function validateRestockQuantity(rawQuantity, currentStock = 0) {
  const parsed = parseBoundedInteger(rawQuantity, {
    min: ITEM_RESTOCK_QUANTITY_MIN,
    max: ITEM_STOCK_MAX,
    label: '補充する数量',
    required: true,
  })
  if (parsed.error) {
    return { error: parsed.error, value: null }
  }
  if (currentStock + parsed.value > ITEM_STOCK_MAX) {
    return {
      error: `在庫数の上限（${ITEM_STOCK_MAX}）を超えるため補充できません`,
      value: null,
    }
  }
  return { error: '', value: parsed.value }
}
