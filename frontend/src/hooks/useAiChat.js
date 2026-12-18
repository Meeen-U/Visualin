import { useState, useRef, useEffect } from 'react'
import { apiPost } from '../api/client'

export const AI_TASK_NAME_MAX_LENGTH = 100

const LIVING_ENV_OPTIONS = ['一人暮らし', 'ファミリー世帯', 'ペットあり']

function getCurrentSeason() {
    const month = new Date().getMonth() + 1
    if (month >= 3 && month <= 5) return '春'
    if (month >= 6 && month <= 8) return '夏'
    if (month >= 9 && month <= 11) return '秋'
    return '冬'
}

function normalizeLivingEnvironment(value) {
    return LIVING_ENV_OPTIONS.includes(value) ? value : LIVING_ENV_OPTIONS[0]
}

function sanitizeSingleLineInput(raw) {
    return Array.from(String(raw || ''))
        .map((ch) => {
            const code = ch.charCodeAt(0)
            return code < 32 || code === 127 ? ' ' : ch
        })
        .join('')
        .replace(/\s+/g, ' ')
        .trim()
}

// AIチャットのカスタムフック

function useAiChat({ onRegisterTask, defaultLivingEnvironment, userId = null }) {
    const [chatMessages, setChatMessages] = useState([
        { id: 0, role: 'ai', text: 'アシスタントAIです。' },
    ])
    const [chatInput, setChatInput] = useState('')
    const [isAiLoading, setIsAiLoading] = useState(false)
    const [showSeasonForm, setShowSeasonForm] = useState(false)
    const [season, setSeason] = useState(getCurrentSeason)

    const normalizedDefaultLivingEnv = normalizeLivingEnvironment(defaultLivingEnvironment)
    const livingEnvBaseKey = `${userId ?? ''}:${normalizedDefaultLivingEnv}`
    const [livingEnvOverride, setLivingEnvOverride] = useState(null)
    const livingEnvironment =
        livingEnvOverride?.baseKey === livingEnvBaseKey
            ? livingEnvOverride.value
            : normalizedDefaultLivingEnv

    const chatAreaRef = useRef(null)
    const chatInputRef = useRef(null)
    const chatMessageIdRef = useRef(1)

    useEffect(() => {
        if (chatAreaRef.current) {
            chatAreaRef.current.scrollTop = chatAreaRef.current.scrollHeight
        }
    }, [chatMessages])

    function addChatMessage(role, text, subtasks = null) {
        const id = chatMessageIdRef.current++
        setChatMessages((prev) => [...prev, { id, role, text, subtasks }])
    }

    async function handleSendChat() {
        const text = sanitizeSingleLineInput(chatInput)
        if (!text || isAiLoading) return

        if (text.length > AI_TASK_NAME_MAX_LENGTH) {
            addChatMessage(
                'ai',
                `相談する家事の内容は${AI_TASK_NAME_MAX_LENGTH}文字以内で入力してください。`
            )
            return
        }

        const rawBeforeSend = chatInput
        addChatMessage('user', text)
        setChatInput('')
        setIsAiLoading(true)

        try {
            const result = await apiPost('/api/ai/breakdown', { task_name: text })
            const subtasks = Array.isArray(result?.subtasks) ? result.subtasks : []
            if (subtasks.length === 0) {
                addChatMessage('ai', '候補を作成できませんでした。別の表現でもう一度お試しください。')
            } else {
                addChatMessage('ai', `「${text}」の細分化`, subtasks)
            }
        } catch (err) {
            // 再送しやすいよう入力欄が空のままなら元の入力内容を戻す
            setChatInput((prev) => (prev ? prev : rawBeforeSend))
            addChatMessage('ai', `すみません、うまく処理できませんでした。\n${err.message}`)
        } finally {
            setIsAiLoading(false)
        }
    }

    async function handleProposeTasks() {
        if (isAiLoading) return
        setShowSeasonForm(false)
        addChatMessage('user', `季節「${season}」・住環境「${livingEnvironment}」でおすすめの家事を教えて`)
        setIsAiLoading(true)

        try {
            const result = await apiPost('/api/ai/propose', {
                season,
                living_environment: livingEnvironment,
            })
            const rawTasks = Array.isArray(result?.proposed_tasks) ? result.proposed_tasks : []
            const subtasks = rawTasks.map((t) => ({
                title: t.title,
                frequency_days: t.frequency_days,
                description: t.description,
            }))
            if (subtasks.length === 0) {
                addChatMessage('ai', '候補を作成できませんでした。しばらくしてから再度お試しください。')
            } else {
                addChatMessage('ai', 'この季節・住環境ですと、こんな家事がおすすめです', subtasks)
            }
        } catch (err) {
            addChatMessage('ai', `すみません、うまく処理できませんでした。\n${err.message}`)
        } finally {
            setIsAiLoading(false)
        }
    }

    function handleChatKeyDown(e) {
        if (e.key === 'Enter' && !e.nativeEvent.isComposing) {
            e.preventDefault()
            handleSendChat()
        }
    }

    function updateLivingEnvironment(value) {
        setLivingEnvOverride({
            baseKey: livingEnvBaseKey,
            value: normalizeLivingEnvironment(value),
        })
    }

    function clearChat() {
        setChatMessages([{ id: 0, role: 'ai', text: '新しいチャットを開始しました。' }])
        chatMessageIdRef.current = 1
    }

    function prefillChatInput(text) {
        setShowSeasonForm(false)
        setChatInput(String(text ?? '').slice(0, AI_TASK_NAME_MAX_LENGTH))
        requestAnimationFrame(() => {
            chatInputRef.current?.focus()
        })
    }

    function openTaskRegisterFromSubtask(subtask) {
        onRegisterTask({
            title: subtask.title,
            frequency_days: subtask.frequency_days,
            description: subtask.description ?? '',
        })
    }

    return {
        chatMessages,
        chatInput,
        setChatInput,
        isAiLoading,
        showSeasonForm,
        setShowSeasonForm,
        season,
        setSeason,
        livingEnvironment,
        setLivingEnvironment: updateLivingEnvironment,
        chatAreaRef,
        chatInputRef,
        handleSendChat,
        handleProposeTasks,
        handleChatKeyDown,
        clearChat,
        prefillChatInput,
        openTaskRegisterFromSubtask,
    }
}

export default useAiChat
