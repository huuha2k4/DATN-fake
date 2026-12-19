import React, { useState, useEffect, useRef, useMemo, type FormEvent } from 'react'
import { useLocation } from 'react-router-dom'
import {
  Zap,
  ShieldCheck,
  BarChart3,
  PieChart,
  Search,
  ChevronDown,
  ChevronRight,
  MoreHorizontal,
  Pencil,
  Trash2,
  MessageSquare,
  Plus,
  ArrowRight,
  Clock,
  Wallet,
  Receipt,
  Sparkles,
  X,
} from 'lucide-react'
import { getStoredUser } from '../../auth/api/authApi'
import { AudioLines, Mic, Square } from 'lucide-react'
import { useWebVoice, voiceEnabled, VoicePanel } from '../voice/webVoice'
import { FormattedMarkdown } from '../components/FormattedMarkdown'
import { FinAiActionCard } from '../components/FinAiActionCard'
import { FinAiChoices } from '../components/FinAiChoices'
import {
  finAiAgentApi,
  FinAiClientError,
  type FinAiActionResponse,
  type FinAiConversationSummary,
  type FinAiClarification,
  type FinAiSelection,
} from '../api/finAiAgentApi'
import { notifyFinAiActionCompleted } from '../../core/utils/finaiSyncEvents'
import { ConfirmDeleteModal } from '../../core/components/ConfirmDeleteModal'
import './AIAssistantScreen.css'

interface Message {
  id: string | number
  author: 'assistant' | 'user'
  text: string
  actions?: FinAiActionResponse[]
  clarification?: FinAiClarification | null
}

const ADULT_QUICK_QUESTIONS = [
  {
    icon: Zap,
    title: 'Thêm giao dịch nhanh',
    subtitle: 'Tạo giao dịch chi tiêu hoặc thu nhập',
    prompt: 'Tôi vừa chi 50.000đ ăn sáng bằng tiền mặt, hãy tạo giao dịch này.',
  },
  {
    icon: ShieldCheck,
    title: 'Thiết lập ngân sách',
    subtitle: 'Đề xuất hạn mức chi tiêu theo danh mục',
    prompt: 'Tạo ngân sách Ăn uống 2 triệu cho tháng này.',
  },
  {
    icon: BarChart3,
    title: 'Tra cứu chi tiêu',
    subtitle: 'Xem tổng tháng và danh mục chi nhiều nhất',
    prompt: 'Tháng này tôi đã chi tiêu hết bao nhiêu tiền? Danh mục nào chiếm nhiều nhất?',
  },
  {
    icon: PieChart,
    title: 'Tư vấn tiết kiệm',
    subtitle: 'Thử một phương án để dành thêm mỗi tháng',
    prompt: 'Tôi muốn tiết kiệm thêm 2 triệu đồng mỗi tháng thì nên điều chỉnh khoản nào?',
  },
]

const CHILD_QUICK_QUESTIONS = [
  {
    icon: Wallet,
    title: 'Số dư ví của em',
    subtitle: 'Hiện tại ví của em còn bao nhiêu tiền?',
    prompt: 'Ví của em hiện tại còn bao nhiêu tiền và tuần này được bố mẹ cấp bao nhiêu?',
  },
  {
    icon: Receipt,
    title: 'Chi tiêu tháng này',
    subtitle: 'Em đã tiêu bao nhiêu tiền và vào những gì?',
    prompt: 'Tháng này em đã chi tiêu bao nhiêu tiền và đã mua những món gì?',
  },
  {
    icon: Clock,
    title: 'Ghi chép tiền tiêu vặt',
    subtitle: 'Tạo giao dịch mua đồ dùng học tập',
    prompt: 'Em vừa mua bút thước hết 20000 tiền mặt, ghi giúp em nhé',
  },
  {
    icon: Sparkles,
    title: 'Lời khuyên tiết kiệm',
    subtitle: 'Làm sao để tích lũy được nhiều tiền hơn?',
    prompt: 'Cho em lời khuyên làm sao để hoàn thành nhiệm vụ và tiết kiệm tiền vào ví thật tốt nhé!',
  },
]

function isSameLocalDay(dateStr?: string): boolean {
  if (!dateStr) return true
  const d = new Date(dateStr)
  if (Number.isNaN(d.getTime())) return true
  const now = new Date()
  return (
    d.getFullYear() === now.getFullYear() &&
    d.getMonth() === now.getMonth() &&
    d.getDate() === now.getDate()
  )
}

function formatConversationTime(dateStr?: string, isToday = false): string {
  if (!dateStr) return 'Vừa xong'
  const d = new Date(dateStr)
  if (Number.isNaN(d.getTime())) return 'Vừa xong'
  if (isToday) {
    return d.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })
  }
  return d.toLocaleDateString('vi-VN', {
    day: '2-digit',
    month: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function AIAssistantScreen({ onNotify }: { onNotify: (message: string) => void }) {
  const location = useLocation()
  const storedUser = getStoredUser()
  const isChildAccount = Boolean(storedUser?.childAccount && storedUser?.childWalletGroupId)
  const quickQuestions = useMemo(
    () => (isChildAccount ? CHILD_QUICK_QUESTIONS : ADULT_QUICK_QUESTIONS),
    [isChildAccount],
  )
  const [query, setQuery] = useState('')
  useEffect(() => {
    if (location.state?.briefingFocus) {
      setQuery(current => current || 'Dựa trên tài chính của tôi, hãy phân tích thu chi gần đây và gợi ý việc nên làm hôm nay.')
    }
  }, [location.key, location.state])
  const [searchHistory, setSearchHistory] = useState('')
  const [earlierExpanded, setEarlierExpanded] = useState(true)
  const [messages, setMessages] = useState<Message[]>([])
  const [conversations, setConversations] = useState<FinAiConversationSummary[]>([])
  const [deletingConversation, setDeletingConversation] = useState<string | null>(null)
  const [pendingDeleteConversation, setPendingDeleteConversation] = useState<FinAiConversationSummary | null>(null)
  const [openMenuId, setOpenMenuId] = useState<string | null>(null)
  const [editingConversationId, setEditingConversationId] = useState<string | null>(null)
  const [editingTitle, setEditingTitle] = useState('')
  const deletedConversations = useRef(new Set<string>())
  const [currentConversationId, setCurrentConversationId] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [isTakingLong, setIsTakingLong] = useState(false)
  const [actionProcessingId, setActionProcessingId] = useState<string | null>(null)
  const [mobileHistoryOpen, setMobileHistoryOpen] = useState(false)

  const messagesEndRef = useRef<HTMLDivElement>(null)
  const pollingRef = useRef<{ [actionId: string]: any }>({})
  const requestAbortRef = useRef<AbortController | null>(null)
  const waitingTextRef = useRef<string | null>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)
  const slowTimerRef = useRef<number | null>(null)
  const isSendingRef = useRef(false)
  const retryKeyRef = useRef<{ prompt: string; key: string } | null>(null)

  const { todayConversations, earlierConversations } = useMemo(() => {
    const keyword = searchHistory.trim().toLowerCase()
    const filtered = keyword
      ? conversations.filter((c) => (c.title || '').toLowerCase().includes(keyword))
      : conversations

    const today: FinAiConversationSummary[] = []
    const earlier: FinAiConversationSummary[] = []
    filtered.forEach((item) => {
      if (isSameLocalDay(item.updatedAt || item.createdAt)) {
        today.push(item)
      } else {
        earlier.push(item)
      }
    })
    return { todayConversations: today, earlierConversations: earlier }
  }, [conversations, searchHistory])

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages, isLoading])

  // Clear any active polling on unmount
  useEffect(() => {
    return () => {
      Object.values(pollingRef.current).forEach((timer) => clearInterval(timer))
      requestAbortRef.current?.abort()
      if (slowTimerRef.current) window.clearTimeout(slowTimerRef.current)
    }
  }, [])

  // Tải danh sách conversations từ Backend
  const voice = useWebVoice(
    text => setQuery(current => [current.trimEnd(), text.trimStart()].filter(Boolean).join(' ')),
    (transcript, result) => {
      setCurrentConversationId(result.conversationId)
      const actions = result.actions as FinAiActionResponse[] | undefined
      const updated = result.type === 'ACTION_UPDATED' ? actions?.[0] : undefined
      setMessages(previous => [
        ...previous.map(message => updated && message.actions
          ? { ...message, actions: message.actions.map(action => action.actionId === updated.actionId ? updated : action) }
          : message),
        { id: crypto.randomUUID(), author: 'user', text: transcript },
        { id: crypto.randomUUID(), author: 'assistant', text: result.message,
          actions: updated ? undefined : actions,
          clarification: result.clarification as FinAiClarification | null | undefined },
      ])
      void loadConversations()
    },
  )

  const [recordingSeconds, setRecordingSeconds] = useState(0)

  useEffect(() => {
    if (voice.mode !== 'input') {
      setRecordingSeconds(0)
      return
    }
    if (voice.state !== 'listening' && voice.state !== 'recording') return
    const timer = window.setInterval(() => {
      setRecordingSeconds((prev) => prev + 1)
    }, 1000)
    return () => window.clearInterval(timer)
  }, [voice.mode, voice.state])

  const formatRecordingTime = (totalSeconds: number) => {
    const mins = Math.floor(totalSeconds / 60)
    const secs = totalSeconds % 60
    return `${mins}:${secs.toString().padStart(2, '0')}`
  }

  useEffect(() => {
    const el = inputRef.current
    if (!el) return
    el.style.height = 'auto'
    const nextHeight = Math.min(el.scrollHeight, 160)
    el.style.height = `${nextHeight}px`
    el.style.overflowY = el.scrollHeight > 160 ? 'auto' : 'hidden'
  }, [query, voice.mode])

  const loadConversations = async () => {
    try {
      const data = await finAiAgentApi.getConversations()
      setConversations(data.filter(item => !deletedConversations.current.has(item.conversationId)))
    } catch {
      // Bỏ qua lỗi kết nối ban đầu
    }
  }

  useEffect(() => {
    loadConversations()

    const handleConversationUpdated = () => {
      loadConversations()
    }
    window.addEventListener('ai:session_updated', handleConversationUpdated)
    return () => {
      window.removeEventListener('ai:session_updated', handleConversationUpdated)
    }
  }, [])

  // Bắt đầu cuộc trò chuyện mới
  const handleNewChat = () => {
    if (voice.mode) voice.stop()
    if (isSendingRef.current) return
    retryKeyRef.current = null
    Object.values(pollingRef.current).forEach((timer) => clearInterval(timer))
    pollingRef.current = {}

    setCurrentConversationId(null)
    setMessages([])
  }

  const handleCancelWait = () => {
    const controller = requestAbortRef.current
    if (!controller) return
    const waitingText = waitingTextRef.current
    if (waitingText) setQuery(inputRef.current?.value || waitingText)
    controller.abort()
    setIsTakingLong(false)
    setIsLoading(false)
  }

  // Khôi phục một cuộc trò chuyện cũ
  const handleSelectConversation = async (item: FinAiConversationSummary) => {
    if (voice.mode) voice.stop()
    if (isSendingRef.current || isLoading || deletingConversation) return
    retryKeyRef.current = null
    setCurrentConversationId(item.conversationId)
    setIsLoading(true)
    try {
      const conv = await finAiAgentApi.getConversation(item.conversationId)
      const rawActions = conv.actions || []
      const actionMap = new Map<string, FinAiActionResponse>()
      rawActions.forEach((act) => actionMap.set(act.actionId, act))

      const mappedMsgs: Message[] = (conv.messages || []).map((m, idx) => {
        let msgActions: FinAiActionResponse[] | undefined = undefined
        if (m.actions && m.actions.length > 0) {
          msgActions = m.actions
        } else if (m.actionIds && m.actionIds.length > 0) {
          msgActions = m.actionIds.map((id) => actionMap.get(id)!).filter(Boolean)
        }

        return {
          id: m.id || `msg-${idx}`,
          author: m.author,
          text: m.text,
          actions: msgActions && msgActions.length > 0 ? msgActions : undefined,
          clarification: m.clarification,
        }
      })

      setMessages(mappedMsgs)

      rawActions.forEach((act) => {
        if (act.status === 'EXECUTING' || act.status === 'CONFIRMED') {
          startPollingAction(act.actionId)
        }
      })
    } catch {
      onNotify('Không thể tải lịch sử cuộc trò chuyện này.')
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => {
    if (!openMenuId) return
    const closeMenu = () => setOpenMenuId(null)
    document.addEventListener('mousedown', closeMenu)
    return () => document.removeEventListener('mousedown', closeMenu)
  }, [openMenuId])

  const handleStartRename = (item: FinAiConversationSummary) => {
    setOpenMenuId(null)
    setEditingConversationId(item.conversationId)
    setEditingTitle(item.title || 'Cuộc trò chuyện mới')
  }

  const handleCommitRename = async (item: FinAiConversationSummary) => {
    const trimmed = editingTitle.trim()
    setEditingConversationId(null)
    if (!trimmed || trimmed === (item.title || '').trim()) return
    try {
      const updated = await finAiAgentApi.renameConversation(item.conversationId, trimmed)
      setConversations(previous =>
        previous.map(conversation =>
          conversation.conversationId === item.conversationId
            ? { ...conversation, title: updated.title || trimmed }
            : conversation,
        ),
      )
    } catch {
      onNotify('Không thể đổi tên cuộc trò chuyện. Vui lòng thử lại.')
    }
  }

  const handleDeleteConversation = (item: FinAiConversationSummary) => {
    if (deletingConversation || isSendingRef.current || isLoading) return
    setPendingDeleteConversation(item)
  }

  const handleConfirmDeleteConversation = async () => {
    const item = pendingDeleteConversation
    if (!item || deletingConversation || isSendingRef.current || isLoading) return
    setDeletingConversation(item.conversationId)
    if (currentConversationId === item.conversationId && voice.mode) voice.stop()
    try {
      await finAiAgentApi.deleteConversation(item.conversationId)
      deletedConversations.current.add(item.conversationId)
      setConversations(previous => previous.filter(conversation => conversation.conversationId !== item.conversationId))
      if (currentConversationId === item.conversationId) handleNewChat()
      setPendingDeleteConversation(null)
    } catch {
      onNotify('Không thể xóa cuộc trò chuyện. Vui lòng thử lại.')
    } finally {
      setDeletingConversation(null)
    }
  }

  // Polling for an executing action (1-2s interval, cap at 30s)
  const startPollingAction = (actionId: string) => {
    if (pollingRef.current[actionId]) return

    let pollCount = 0
    const maxPolls = 15
    const timer = setInterval(async () => {
      pollCount++
      try {
        const updated = await finAiAgentApi.getAction(actionId)
        updateActionState(updated)

        if (updated.status !== 'EXECUTING' && updated.status !== 'CONFIRMED') {
          clearInterval(timer)
          delete pollingRef.current[actionId]

          if (updated.status === 'COMPLETED') {
            onNotify('Hành động đã được thực hiện thành công!')
            notifyFinAiActionCompleted({
              toolName: updated.toolName,
              actionId: updated.actionId,
              result: updated.result,
            })
          }
        }
      } catch {
        // Continue polling
      }

      if (pollCount >= maxPolls) {
        clearInterval(timer)
        delete pollingRef.current[actionId]
      }
    }, 2000)

    pollingRef.current[actionId] = timer
  }

  const updateActionState = (updatedAction: FinAiActionResponse) => {
    setMessages((prev) =>
      prev.map((msg) => {
        if (!msg.actions) return msg
        return {
          ...msg,
          actions: msg.actions.map((act) =>
            act.actionId === updatedAction.actionId ? updatedAction : act
          ),
        }
      })
    )
  }

  const handleConfirmAction = async (actionId: string) => {
    setActionProcessingId(actionId)
    try {
      const res = await finAiAgentApi.confirmAction(actionId)
      updateActionState(res)

      if (res.status === 'COMPLETED') {
        onNotify('Xác nhận thành công! Đã thực hiện thay đổi dữ liệu.')
        notifyFinAiActionCompleted({
          toolName: res.toolName,
          actionId: res.actionId,
          result: res.result,
        })
      } else if (res.status === 'EXECUTING' || res.status === 'CONFIRMED') {
        startPollingAction(actionId)
      } else if (res.status === 'FAILED') {
        onNotify(res.error || 'Thực hiện hành động thất bại.')
      }
    } catch (err: any) {
      try {
        const recovered = await finAiAgentApi.getAction(actionId)
        updateActionState(recovered)
        if (recovered.status === 'COMPLETED') {
          onNotify('Hành động đã hoàn thành.')
          notifyFinAiActionCompleted({
            toolName: recovered.toolName,
            actionId: recovered.actionId,
            result: recovered.result,
          })
          return
        }
      } catch {}

      const msg = err instanceof FinAiClientError ? err.message : 'Có lỗi xảy ra khi xác nhận hành động.'
      onNotify(msg)
    } finally {
      setActionProcessingId(null)
    }
  }

  const handleCancelAction = async (actionId: string) => {
    setActionProcessingId(actionId)
    try {
      const res = await finAiAgentApi.cancelAction(actionId)
      updateActionState(res)
      onNotify('Đã hủy bỏ đề xuất hành động.')
    } catch (err: any) {
      const msg = err instanceof FinAiClientError ? err.message : 'Không thể hủy hành động này.'
      onNotify(msg)
    } finally {
      setActionProcessingId(null)
    }
  }

  const handleSendMessage = async (textToSend: string, selection?: FinAiSelection) => {
    const prompt = textToSend.trim()
    if (!prompt || isLoading || isSendingRef.current || deletingConversation) return
    isSendingRef.current = true

    if (voice.mode) voice.stop()
    const userMsg: Message = { id: `user-${Date.now()}`, author: 'user', text: prompt }
    setMessages((prev) => [...prev, userMsg])
    setQuery('')
    setIsLoading(true)
    setIsTakingLong(false)
    const controller = new AbortController()
    const retryTag = selection ? JSON.stringify(selection) : prompt
    const idempotencyKey =
      retryKeyRef.current?.prompt === retryTag
        ? retryKeyRef.current.key
        : globalThis.crypto?.randomUUID?.() || `finai-${Date.now()}-${Math.random().toString(36).slice(2)}`
    retryKeyRef.current = { prompt: retryTag, key: idempotencyKey }
    requestAbortRef.current = controller
    waitingTextRef.current = selection ? null : prompt
    slowTimerRef.current = window.setTimeout(() => setIsTakingLong(true), 10000)

    try {
      const res = await finAiAgentApi.sendMessage(
        prompt,
        currentConversationId || undefined,
        controller.signal,
        idempotencyKey,
        selection
      )
      if (controller.signal.aborted) {
        setMessages((prev) => prev.filter((item) => item.id !== userMsg.id))
        return
      }
      retryKeyRef.current = null

      if (res.conversationId && res.conversationId !== currentConversationId) {
        setCurrentConversationId(res.conversationId)
        loadConversations()
      }

      const assistantMsg: Message = {
        id: `assistant-${Date.now()}`,
        author: 'assistant',
        text: res.message || 'Tôi đã xử lý yêu cầu của bạn.',
        actions: res.actions && res.actions.length > 0 ? res.actions : undefined,
        clarification: res.clarification,
      }
      setMessages((prev) => [...prev, assistantMsg])

      if (res.actions) {
        res.actions.forEach((act) => {
          if (act.status === 'EXECUTING' || act.status === 'CONFIRMED') {
            startPollingAction(act.actionId)
          }
        })
      }
    } catch (err: unknown) {
      if (controller.signal.aborted || err instanceof FinAiClientError && err.errorCode === 'REQUEST_CANCELLED') {
        setMessages((prev) => prev.filter((item) => item.id !== userMsg.id))
        if (!selection) setQuery((draft) => draft || prompt)
        return
      }
      if (err instanceof FinAiClientError && err.errorCode === 'AI_DRAFT_STALE') {
        setMessages((prev) => prev.map((item) => ({ ...item, clarification: null })))
      }
      const isBusinessNotice =
        err instanceof FinAiClientError &&
        (err.errorCode === 'BUSINESS_CONFLICT' || err.errorCode === 'INVALID_REQUEST')
      if (isBusinessNotice) {
        retryKeyRef.current = null
      }
      if (!selection && !isBusinessNotice && retryKeyRef.current?.key === idempotencyKey) {
        setQuery((draft) => draft || prompt)
      }
      const errMsg =
        err instanceof FinAiClientError
          ? [err.message, !isBusinessNotice && err.requestId && `Mã yêu cầu: ${err.requestId}`]
              .filter(Boolean)
              .join(' ')
          : 'FinAI đang tạm gián đoạn. Vui lòng thử lại sau.'
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          author: 'assistant',
          text: errMsg,
        },
      ])
    } finally {
      if (slowTimerRef.current) window.clearTimeout(slowTimerRef.current)
      slowTimerRef.current = null
      requestAbortRef.current = null
      waitingTextRef.current = null
      isSendingRef.current = false
      setIsTakingLong(false)
      setIsLoading(false)
    }
  }

  const handleSubmit = async (e?: FormEvent) => {
    if (e) e.preventDefault()
    await handleSendMessage(query)
  }

  const handleSelectQuickPrompt = (promptText: string) => {
    setQuery(promptText)
    inputRef.current?.focus()
  }

  const renderConversationItem = (item: FinAiConversationSummary, isToday: boolean) => {
    const isActive = currentConversationId === item.conversationId
    const isMenuOpen = openMenuId === item.conversationId
    const isEditing = editingConversationId === item.conversationId
    return (
      <div
        key={item.conversationId}
        data-conversation-id={item.conversationId}
        onClick={() => {
          if (isEditing) return
          handleSelectConversation(item)
          setMobileHistoryOpen(false)
        }}
        className={`session-item-row ${isActive ? 'active' : ''} ${isMenuOpen ? 'menu-open' : ''}`}
      >
        <div className="session-title-wrap">
          <span className="session-icon-circle">
            <MessageSquare size={15} strokeWidth={2} />
          </span>
          <div className="session-info">
            {isEditing ? (
              <input
                type="text"
                className="session-rename-input"
                value={editingTitle}
                autoFocus
                maxLength={80}
                onClick={event => event.stopPropagation()}
                onChange={event => setEditingTitle(event.target.value)}
                onBlur={() => void handleCommitRename(item)}
                onKeyDown={event => {
                  if (event.key === 'Enter') {
                    event.preventDefault()
                    void handleCommitRename(item)
                  } else if (event.key === 'Escape') {
                    event.preventDefault()
                    setEditingConversationId(null)
                  }
                }}
              />
            ) : (
              <span className="session-title-text">{item.title || 'Cuộc trò chuyện mới'}</span>
            )}
            <span className="session-time-text">
              {formatConversationTime(item.updatedAt || item.createdAt, isToday)}
            </span>
          </div>
        </div>
        <div className="session-menu-anchor" onMouseDown={event => event.stopPropagation()}>
          <button
            type="button"
            className="session-more-dots"
            title="Tùy chọn hội thoại"
            aria-label={`Tùy chọn hội thoại ${item.title || ''}`.trim()}
            aria-expanded={isMenuOpen}
            disabled={!!deletingConversation || isLoading}
            onClick={event => {
              event.stopPropagation()
              setOpenMenuId(prev => (prev === item.conversationId ? null : item.conversationId))
            }}
          >
            <MoreHorizontal size={16} />
          </button>
          {isMenuOpen && (
            <div className="session-context-menu" role="menu">
              <button
                type="button"
                role="menuitem"
                className="session-context-item"
                onClick={event => {
                  event.stopPropagation()
                  handleStartRename(item)
                }}
              >
                <Pencil size={14} />
                <span>Đổi tên</span>
              </button>
              <button
                type="button"
                role="menuitem"
                className="session-context-item is-danger"
                onClick={event => {
                  event.stopPropagation()
                  setOpenMenuId(null)
                  void handleDeleteConversation(item)
                }}
              >
                <Trash2 size={14} />
                <span>Xóa</span>
              </button>
            </div>
          )}
        </div>
      </div>
    )
  }

  return (
    <div className="ai-copilot-container">
      {/* SIDEBAR BÊN TRÁI: QUẢN LÝ CUỘC TRÒ CHUYỆN */}
      {mobileHistoryOpen && (
        <div className="ai-sidebar-backdrop" onClick={() => setMobileHistoryOpen(false)} />
      )}
      <aside className={`ai-sidebar ${mobileHistoryOpen ? 'is-mobile-open' : ''}`}>
        <div className="ai-sidebar-header">
          <button
            type="button"
            onClick={() => {
              handleNewChat()
              setMobileHistoryOpen(false)
            }}
            className="btn-new-chat-prominent"
          >
            <Plus size={17} strokeWidth={2.4} />
            <span>Cuộc trò chuyện mới</span>
          </button>

          <div className="ai-sidebar-search">
            <Search size={15} className="ai-sidebar-search-icon" />
            <input
              type="text"
              value={searchHistory}
              onChange={(e) => setSearchHistory(e.target.value)}
              placeholder="Tìm trong hội thoại..."
              className="ai-sidebar-search-input"
            />
          </div>
        </div>

        <div className="ai-sidebar-body">
          {todayConversations.length === 0 && earlierConversations.length === 0 ? (
            <div className="ai-sidebar-empty">
              {searchHistory.trim()
                ? 'Không tìm thấy cuộc trò chuyện phù hợp.'
                : 'Chưa có lịch sử trò chuyện nào.'}
            </div>
          ) : (
            <>
              {todayConversations.length > 0 && (
                <div className="ai-history-group">
                  <div className="ai-section-title">Hôm nay</div>
                  <div className="ai-history-list">
                    {todayConversations.map((item) => renderConversationItem(item, true))}
                  </div>
                </div>
              )}

              {earlierConversations.length > 0 && (
                <div className="ai-history-group">
                  <button
                    type="button"
                    onClick={() => setEarlierExpanded((prev) => !prev)}
                    className="ai-section-toggle"
                  >
                    <span>Trước đó</span>
                    {earlierExpanded ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
                  </button>
                  {earlierExpanded && (
                    <div className="ai-history-list">
                      {earlierConversations.map((item) => renderConversationItem(item, false))}
                    </div>
                  )}
                </div>
              )}
            </>
          )}
        </div>
      </aside>

      {/* KHUNG TRÒ CHUYỆN TRUNG TÂM (MAIN CHAT AREA) */}
      <main className="ai-main-chat-area">
        {/* Mobile-only top toolbar to toggle conversation drawer */}
        <div className="ai-mobile-bar">
          <button
            type="button"
            onClick={() => setMobileHistoryOpen(true)}
            className="btn-mobile-history"
            title="Lịch sử hội thoại"
            aria-label="Mở lịch sử hội thoại"
          >
            <Clock size={15} />
            <span>Lịch sử</span>
          </button>
          <button
            type="button"
            onClick={handleNewChat}
            className="btn-mobile-new-chat"
          >
            <Plus size={14} />
            <span>Phiên mới</span>
          </button>
        </div>

        {/* Vùng hiển thị tin nhắn hoặc Màn hình chào mừng */}
        <div className={`finai-voice-body ${voice.mode === 'conversation' ? 'is-split' : ''}`}>
          {voice.mode === 'conversation' && <VoicePanel voice={voice} reconnect={() => voice.start('conversation', currentConversationId)} />}
          <div className="finai-voice-chat">
            {voice.mode === 'conversation' && <h2>Nội dung hội thoại</h2>}
        <div className={`ai-messages-scrollview ${messages.length === 0 ? 'is-empty' : ''}`}>
          {messages.length === 0 ? (
            <div className="welcome-hero-box">
              <div className="welcome-logo-badge">
                <img src="/finai-avatar.jpg" alt="FinAI" className="ai-avatar-img" />
              </div>
              <h1 className="welcome-title">
                {isChildAccount
                  ? 'Xin chào! FinAI có thể giúp gì cho em hôm nay?'
                  : 'Xin chào! Tôi có thể giúp gì cho bạn hôm nay?'}
              </h1>
              <p className="welcome-desc">
                {isChildAccount ? (
                  <>
                    FinAI có thể giúp em xem số dư ví, thống kê chi tiêu và{' '}
                    <strong>trực tiếp ghi chép tiền tiêu vặt</strong> theo yêu cầu của em.
                  </>
                ) : (
                  <>
                    Tra cứu tài chính, thử phương án tiết kiệm hoặc chuẩn bị giao dịch để bạn xác nhận.
                    Chọn một gợi ý để chỉnh sửa trước khi gửi.
                  </>
                )}
              </p>

              <div className="quick-prompts-grid">
                {quickQuestions.map((q, idx) => {
                  const IconComponent = q.icon
                  return (
                    <button
                      key={idx}
                      type="button"
                      onClick={() => handleSelectQuickPrompt(q.prompt)}
                      className="prompt-card-btn"
                    >
                      <span className="prompt-card-icon">
                        <IconComponent size={18} strokeWidth={2.1} />
                      </span>
                      <div className="prompt-card-copy">
                        <span className="prompt-card-title">{q.title}</span>
                        <span className="prompt-card-sub">{q.subtitle}</span>
                      </div>
                    </button>
                  )
                })}
              </div>
            </div>
          ) : (
            <div className="ai-messages-inner">
              {messages.map((msg) => {
                const isAssistant = msg.author === 'assistant'
                return (
                  <div
                    key={msg.id}
                    className={`chat-row ${isAssistant ? 'assistant-row' : 'user-row'}`}
                  >
                    {isAssistant && (
                      <div className="message-avatar assistant-avatar">
                        <img src="/finai-avatar.jpg" alt="FinAI" className="ai-avatar-img" />
                      </div>
                    )}
                    <div className="message-bubble">
                      {isAssistant ? <FormattedMarkdown content={msg.text} /> : msg.text}
                      {msg.clarification && (
                        <FinAiChoices
                          key={msg.clarification.draftId}
                          clarification={msg.clarification}
                          disabled={
                            isLoading ||
                            messages.filter((item) => !String(item.id).startsWith('err-')).at(-1)?.id !==
                              msg.id
                          }
                          onSelect={handleSendMessage}
                        />
                      )}

                      {msg.actions && msg.actions.length > 0 && (
                        <div className="action-cards-container">
                          {msg.actions.map((act) => (
                            <FinAiActionCard
                              key={act.actionId}
                              action={act}
                              onConfirm={handleConfirmAction}
                              onCancel={handleCancelAction}
                              isProcessing={actionProcessingId === act.actionId}
                            />
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                )
              })}

              {isLoading && requestAbortRef.current && (
                <div className="chat-row assistant-row typing-row">
                  <div className="message-avatar assistant-avatar">
                    <img src="/finai-avatar.jpg" alt="FinAI" className="ai-avatar-img" />
                  </div>
                  <div className="ai-typing-indicator">
                    <div className="typing-dot" />
                    <div className="typing-dot" />
                    <div className="typing-dot" />
                    <span role="status">
                      {isTakingLong ? 'FinAI vẫn đang xử lý yêu cầu của bạn...' : 'FinAI đang suy nghĩ...'}
                    </span>
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* Khung nhập liệu phía dưới */}
        <div className="ai-input-wrapper">
          {voiceEnabled && voice.mode === 'input' ? (
            <div className={`ai-input-card is-voice-recording ${voice.state === 'error' ? 'is-voice-error' : ''}`}>
              <div className="ai-voice-recording-left">
                {voice.state === 'error' ? (
                  <span className="ai-voice-inline-status is-error" role="status">
                    {voice.notice || 'Không thể ghi âm lúc này.'}
                  </span>
                ) : voice.state === 'processing' ? (
                  <span className="ai-voice-inline-status" role="status">
                    Đang nhận diện giọng nói...
                  </span>
                ) : voice.state === 'connecting' ? (
                  <span className="ai-voice-inline-status" role="status">
                    Đang kết nối micro...
                  </span>
                ) : (
                  <div className="ai-voice-waveform" aria-label="Đang ghi âm">
                    {Array.from({ length: 32 }).map((_, i) => (
                      <span
                        key={i}
                        className="ai-voice-bar"
                        style={{ animationDelay: `${(i % 9) * 0.09}s` }}
                      />
                    ))}
                  </div>
                )}
              </div>

              <div className="ai-voice-recording-right">
                {(voice.state === 'listening' || voice.state === 'recording') && (
                  <span className="ai-voice-timer">{formatRecordingTime(recordingSeconds)}</span>
                )}
                <button
                  type="button"
                  className="btn-voice-cancel"
                  onClick={voice.stop}
                  title="Hủy ghi âm"
                  aria-label="Hủy ghi âm"
                >
                  <X size={16} />
                </button>
                <button
                  type="button"
                  className="btn-voice-stop-circle"
                  onClick={() =>
                    voice.state === 'listening' || voice.state === 'recording'
                      ? voice.finish()
                      : voice.stop()
                  }
                  disabled={voice.state === 'processing'}
                  title={voice.state === 'error' ? 'Đóng' : 'Xong'}
                  aria-label={voice.state === 'error' ? 'Đóng' : 'Dừng và chuyển thành văn bản'}
                >
                  <Square size={14} fill="currentColor" />
                </button>
              </div>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="ai-input-card">
              <textarea
                ref={inputRef}
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault()
                    handleSubmit()
                  }
                }}
                rows={1}
                placeholder="Hỏi hoặc ra lệnh cho FinAI..."
                className="ai-textarea"
              />
              {query.length > 0 && !isLoading && (
                <button
                  type="button"
                  className="btn-clear-input"
                  onClick={() => {
                    setQuery('')
                    inputRef.current?.focus()
                  }}
                  title="Xóa nội dung"
                  aria-label="Xóa nội dung"
                >
                  <X size={16} />
                </button>
              )}
              {voiceEnabled && voice.mode !== 'conversation' && query.length === 0 && (
                <div className="finai-input-voice-actions" aria-label="Chế độ giọng nói">
                  <button
                    type="button"
                    className="finai-pill-btn is-outline"
                    aria-pressed={false}
                    disabled={isLoading}
                    onClick={() => voice.start('input')}
                    title="Nhập giọng nói"
                  >
                    <Mic size={15} />
                    <span>Giọng nói</span>
                  </button>
                  <button
                    type="button"
                    className="finai-pill-btn is-soft"
                    aria-pressed={false}
                    disabled={isLoading || !!deletingConversation}
                    onClick={() => voice.start('conversation', currentConversationId)}
                    title="Trò chuyện Voice với FinAI"
                  >
                    <AudioLines size={16} />
                    <span>Voice</span>
                  </button>
                </div>
              )}
              {isLoading && requestAbortRef.current ? (
                <button
                  key="stop"
                  type="button"
                  onClick={handleCancelWait}
                  className="btn-send-message btn-stop-message"
                  title="Dừng phản hồi"
                  aria-label="Dừng phản hồi"
                >
                  <span className="stop-square-icon" aria-hidden="true" />
                </button>
              ) : (
                <button
                  key="send"
                  type="submit"
                  disabled={!query.trim() || isLoading}
                  className="btn-send-message"
                  title="Gửi tin nhắn (Enter)"
                  aria-label="Gửi tin nhắn"
                >
                  <ArrowRight size={18} strokeWidth={2.2} />
                </button>
              )}
            </form>
          )}
        </div>
          </div>
        </div>
      </main>

      <ConfirmDeleteModal
        isOpen={!!pendingDeleteConversation}
        title="Xóa cuộc trò chuyện?"
        subtitle="Hành động này không thể hoàn tác"
        itemTypeLabel="Cuộc trò chuyện"
        itemName={pendingDeleteConversation?.title || 'Cuộc trò chuyện mới'}
        message="Bạn có chắc chắn muốn xóa cuộc trò chuyện này khỏi lịch sử FinAI không?"
        confirmText="Xóa"
        cancelText="Hủy"
        isDeleting={!!deletingConversation}
        onConfirm={handleConfirmDeleteConversation}
        onClose={() => {
          if (!deletingConversation) setPendingDeleteConversation(null)
        }}
      />
    </div>
  )
}
