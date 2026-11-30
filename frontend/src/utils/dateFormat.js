const historyDateFormatter = new Intl.DateTimeFormat('ja-JP', {
    timeZone: 'Asia/Tokyo',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
})

/**
 * ISO 8601 形式の日時文字列を日本時間の "YYYY/MM/DD HH:mm" に整形する。
 * 無効な値の場合は "日時不明" を返す。
 */
export function formatHistoryDateTime(value) {
    if (!value) return '日時不明'
    const date = new Date(value)
    if (Number.isNaN(date.getTime())) return '日時不明'

    const parts = historyDateFormatter.formatToParts(date)
    const map = {}
    for (const part of parts) {
        if (part.type !== 'literal') {
            map[part.type] = part.value
        }
    }

    if (!map.year || !map.month || !map.day || !map.hour || !map.minute) {
        return '日時不明'
    }

    return `${map.year}/${map.month}/${map.day} ${map.hour}:${map.minute}`
}
