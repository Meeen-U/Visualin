import {
    TASK_FREQUENCY_MAX,
    TASK_FREQUENCY_MIN,
    TASK_FREQUENCY_PRESETS,
    TASK_WEEKDAY_OPTIONS,
} from '../../utils/validation'

function TaskRepeatFields({
    repeatType,
    frequency,
    repeatWeekdays,
    errors,
    isSubmitting,
    onRepeatTypeChange,
    onFrequencyChange,
    onToggleWeekday,
}) {
    const trimmedFrequency = String(frequency).trim()

    return (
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
                    onClick={() => onRepeatTypeChange('interval_days')}
                >
                    日数で指定
                </button>
                <button
                    type="button"
                    className={`repeat-mode-btn${repeatType === 'weekly_days' ? ' is-active' : ''}`}
                    aria-pressed={repeatType === 'weekly_days'}
                    disabled={isSubmitting}
                    onClick={() => onRepeatTypeChange('weekly_days')}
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
                        onChange={(e) => onFrequencyChange(e.target.value)}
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
                                    onClick={() => onFrequencyChange(String(preset.days))}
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
                                    onClick={() => onToggleWeekday(option.value)}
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
    )
}

export default TaskRepeatFields
