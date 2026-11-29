import { useState, useRef, useEffect } from 'react'
import { apiPost } from '../api/client'

const LIVING_ENV_STORAGE_KEY = 'visualin_living_environment'
const LIVING_ENV_OPTIONS = ['一人暮らし', 'ファミリー世帯', 'ペットあり']

function getCurrentSeason() {
    const month = new Date().getMonth() + 1
    if (month >= 3 && month <= 5) return '春'
    if (month >= 6 && month <= 8) return '夏'
    if (month >= 9 && month <= 11) return '秋'
    return '冬'
}

function getInitialLivingEnvironment() {
    try {
        const saved = localStorage.getItem(LIVING_ENV_STORAGE_KEY)
        if (saved && LIVING_ENV_OPTIONS.includes(saved)) {
            return saved
        }
    } catch {
        // localStorageが利用できない環境ではデフォルト値を使う
    }
    return LIVING_ENV_OPTIONS[0]
}

// AIチャットのカスタムフック

function useAiChat({ onRegisterTask }) {
    const [chatMessages, setChatMessages] = useState([
        { id: 0, role: 'ai', text: 'アシスタントAIです。'},
    ])
    const [chatInput, setChatInput] = useState('')
    const [isAiLoading, setIsAiLoading] = useState(false)
    const [showSeasonForm, setShowSeasonForm] = useState(false)
    const [season, setSeason] = useState(getCurrentSeason)
    const [livingEnvironment, setLivingEnvironment] = useState(getInitialLivingEnvironment)

    const chatAreaRef = useRef(null)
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
        const text = chatInput.trim()
        if (!text || isAiLoading) return

        addChatMessage('user', text)
        setChatInput('')
        setIsAiLoading(true)

        try {
            const result = await apiPost('/api/ai/breakdown', { task_name: text })
            addChatMessage('ai', `「${text}」の細分化`, result.subtasks)
        } catch (err) {
            addChatMessage('ai', `すみません。うまく処理できませんでした(${err.message})`)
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
            const subtasks = result.proposed_tasks.map((t) => ({
                title: t.title,
                frequency_days: t.frequency_days,
                description: t.description,
            }))
            addChatMessage('ai', `この季節・住環境ですと、こんな家事がおすすめです`, subtasks)
        } catch (err) {
            addChatMessage('ai', `すみません、うまく処理できませんでした(${err.message})`)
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
        setLivingEnvironment(value)
        try {
            localStorage.setItem(LIVING_ENV_STORAGE_KEY, value)
        } catch {
            // localStorageが利用できない環境では保存をスキップ
        }
    }

    function clearChat() {
        setChatMessages([{ id: 0, role: 'ai', text: '新しいチャットを開始しました。'}])
        chatMessageIdRef.current = 1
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
        handleSendChat,
        handleProposeTasks,
        handleChatKeyDown,
        clearChat,
        openTaskRegisterFromSubtask,
    }
}

export default useAiChat