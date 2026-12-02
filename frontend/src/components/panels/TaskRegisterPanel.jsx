import { useState } from 'react'
import FloatingPanel from '../FloatingPanel'
import {
    CATEGORY_MAX_LENGTH,
    TASK_DESCRIPTION_MAX_LENGTH,
    TASK_DUE_DATE_PRESETS,
    TASK_FREQUENCY_MAX,
    TASK_FREQUENCY_MIN,
    TASK_FREQUENCY_PRESETS,
    TASK_TITLE_MAX_LENGTH,
    TASK_WEEKDAY_OPTIONS,
    getOffsetDateString,
    validateTaskForm,
} from '../../utils/validation'

function TaskRegisterForm({ onSubmit, categoryOptions, initialValues, isSubmitting }) {
    const [title, setTitle] = useState(initialValues?.title ?? '')
    const [category, setCategory] = useState('')
    const [dueDate, setDueDate] = useState('')
    const [repeatType, setRepeatType] = useState(
        initialValues?.repeat_type === 'weekly_days' ? 'weekly_days' : 'interval_days'
    )
    const [repeatWeekdays, setRepeatWeekdays] = useState(
        Array.isArray(initialValues?.repeat_weekdays) ? [...initialValues.repeat_weekdays] : []
    )
    const [frequency, setFrequency] = useState(
        initialValues?.frequency_days != null ? String(initialValues.frequency_days) : ''
    )
    const [description, setDescription] = useState(initialValues?.description ?? '')
    const [errors, setErrors] = useState({})

    function clearError(field) {
        setErrors((prev) => {
            if (!prev[field]) return prev
            const next = { ...prev }
            delete next[field]
            return next
        })
    }

    function handleRepeatTypeChange(nextType) {
        setRepeatType(nextType)
        clearError('frequency')
        clearError('repeatWeekdays')
    }

    function toggleWeekday(dayValue) {
        setRepeatWeekdays((prev) =>
            prev.includes(dayValue)
                ? prev.filter((day) => day !== dayValue)
                : [...prev, dayValue].sort((a, b) => a - b)
        )
        clearError('repeatWeekdays')
    }

    function handleSubmit(e) {
        e.preventDefault()
        if (isSubmitting) return

        const { errors: validationErrors, payload } = validateTaskForm({
            title,
            category,
            description,
            dueDate,
            frequency,
            repeatType,
            repeatWeekdays,
        })

        if (!payload) {
            setErrors(validationErrors)
            return
        }

        setErrors({})
        onSubmit(payload)
    }

    const trimmedFrequency = String(frequency).trim()

    return (
        <form onSubmit={handleSubmit} noValidate>
            <div className="form-group">
                <label>
                    家事の名前 <span className="required-mark" aria-hidden="true">*</span>
                </label>
                <input
                    type="text"
                    placeholder="例：ゴミ出し"
                    maxLength={TASK_TITLE_MAX_LENGTH}
                    required
                    aria-invalid={Boolean(errors.title)}
                    className={errors.title ? 'input-error' : undefined}
                    value={title}
                    onChange={(e) => {
                        setTitle(e.target.value)
                        clearError('title')
                    }}
                />
                {errors.title ? (
                    <p className="form-error" role="alert">
                        {errors.title}
                    </p>
                ) : null}
            </div>
            <div className="form-group">
                <label>カテゴリ</label>
                <input
                    type="text"
                    list="task-category-options"
                    placeholder="例：水回り"
                    maxLength={CATEGORY_MAX_LENGTH}
                    aria-invalid={Boolean(errors.category)}
                    className={errors.category ? 'input-error' : undefined}
                    value={category}
                    onChange={(e) => {
                        setCategory(e.target.value)
                        clearError('category')
                    }}
                />
                <datalist id="task-category-options">
                    {categoryOptions.map((c) => (
                        <option key={c} value={c} />
                    ))}
                </datalist>
                {errors.category ? (
                    <p className="form-error" role="alert">
                        {errors.category}
                    </p>
                ) : null}
            </div>
            <div className="form-group">
                <label>説明</label>
                <textarea
                    rows={3}
                    maxLength={TASK_DESCRIPTION_MAX_LENGTH}
                    aria-invalid={Boolean(errors.description)}
                    className={errors.description ? 'input-error' : undefined}
                    value={description}
                    onChange={(e) => {
                        setDescription(e.target.value)
                        clearError('description')
                    }}
                />
                {errors.description ? (
                    <p className="form-error" role="alert">
                        {errors.description}
                    </p>
                ) : null}
            </div>
            <div className="form-group">
                <label>次回予定日</label>
                <input
                    type="date"
                    aria-invalid={Boolean(errors.dueDate)}
                    className={errors.dueDate ? 'input-error' : undefined}
                    value={dueDate}
                    onChange={(e) => {
                        setDueDate(e.target.value)
                        clearError('dueDate')
                    }}
                />
                <div className="quick-preset-group" aria-label="次回予定日のクイック入力">
                    {TASK_DUE_DATE_PRESETS.map((preset) => {
                        const targetDate = getOffsetDateString(preset.offsetDays)
                        const isActive = dueDate === targetDate
                        return (
                            <button
                                key={preset.label}
                                type="button"
                                className={`quick-preset-btn${isActive ? ' is-active' : ''}`}
                                disabled={isSubmitting}
                                onClick={() => {
                                    setDueDate(targetDate)
                                    clearError('dueDate')
                                }}
                            >
                                {preset.label}
                            </button>
                        )
                    })}
                </div>
                {errors.dueDate ? (
                    <p className="form-error" role="alert">
                        {errors.dueDate}
                    </p>
                ) : null}
            </div>
            <div className="form-group">
                <label>
                    繰り返し <span className="required-mark" aria-hidden="true">*</span>
                </label>
                <div className="repeat-mode-toggle" role="group" aria-label="繰り返し方法の選択">
                    <button
                        type="button"
                        className={`repeat-mode-btn${repeatType === 'interval_days' ? ' is-active' : ''}`}
                        aria-pressed={repeatType === 'interval_days'}
                        disabled={isSubmitting}
                        onClick={() => handleRepeatTypeChange('interval_days')}
                    >
                        日数で指定
                    </button>
                    <button
                        type="button"
                        className={`repeat-mode-btn${repeatType === 'weekly_days' ? ' is-active' : ''}`}
                        aria-pressed={repeatType === 'weekly_days'}
                        disabled={isSubmitting}
                        onClick={() => handleRepeatTypeChange('weekly_days')}
                    >
                        曜日で指定
                    </button>
                </div>
                {repeatType === 'interval_days' ? (
                    <>
                        <input
                            type="number"
                            placeholder="7"
                            min={TASK_FREQUENCY_MIN}
                            max={TASK_FREQUENCY_MAX}
                            step={1}
                            required
                            aria-label="繰り返し間隔（日）"
                            aria-invalid={Boolean(errors.frequency)}
                            className={errors.frequency ? 'input-error' : undefined}
                            value={frequency}
                            onChange={(e) => {
                                setFrequency(e.target.value)
                                clearError('frequency')
                            }}
                        />
                        <div className="quick-preset-group" aria-label="繰り返し間隔のクイック選択">
                            {TASK_FREQUENCY_PRESETS.map((preset) => {
                                const isActive = trimmedFrequency === String(preset.days)
                                return (
                                    <button
                                        key={preset.days}
                                        type="button"
                                        className={`quick-preset-btn${isActive ? ' is-active' : ''}`}
                                        disabled={isSubmitting}
                                        onClick={() => {
                                            setFrequency(String(preset.days))
                                            clearError('frequency')
                                        }}
                                    >
                                        {preset.label}
                                    </button>
                                )
                            })}
                        </div>
                        {errors.frequency ? (
                            <p className="form-error" role="alert">
                                {errors.frequency}
                            </p>
                        ) : null}
                    </>
                ) : (
                    <>
                        <div className="weekday-picker" role="group" aria-label="繰り返す曜日を選択">
                            {TASK_WEEKDAY_OPTIONS.map((option) => {
                                const isSelected = repeatWeekdays.includes(option.value)
                                const dayClass =
                                    option.value === 5
                                        ? ' is-sat'
                                        : option.value === 6
                                          ? ' is-sun'
                                          : ''
                                return (
                                    <button
                                        key={option.value}
                                        type="button"
                                        className={`weekday-btn${dayClass}${isSelected ? ' is-active' : ''}`}
                                        aria-pressed={isSelected}
                                        disabled={isSubmitting}
                                        onClick={() => toggleWeekday(option.value)}
                                    >
                                        {option.label}
                                    </button>
                                )
                            })}
                        </div>
                        {errors.repeatWeekdays ? (
                            <p className="form-error" role="alert">
                                {errors.repeatWeekdays}
                            </p>
                        ) : null}
                    </>
                )}
            </div>
            <button type="submit" className="btn" disabled={isSubmitting}>
                {isSubmitting ? '登録中...' : '登録を確定'}
            </button>
        </form>
    )
}

function TaskRegisterPanel({
    isOpen,
    onClose,
    onSubmit,
    categoryOptions = [],
    initialValues,
    isSubmitting = false,
}) {
    const formKey = initialValues
        ? `${initialValues.title ?? ''}-${initialValues.frequency_days ?? ''}-${initialValues.repeat_type ?? ''}-${Array.isArray(initialValues.repeat_weekdays) ? initialValues.repeat_weekdays.join(',') : ''}-${initialValues.description ?? ''}`
        : 'new'

    return (
        <FloatingPanel
            title="タスク新規登録"
            isOpen={isOpen}
            onClose={onClose}
            initialTop="15%"
            initialLeft="10%"
        >
            <TaskRegisterForm
                key={formKey}
                onSubmit={onSubmit}
                categoryOptions={categoryOptions}
                initialValues={initialValues}
                isSubmitting={isSubmitting}
            />
        </FloatingPanel>
    )
}

export default TaskRegisterPanel
