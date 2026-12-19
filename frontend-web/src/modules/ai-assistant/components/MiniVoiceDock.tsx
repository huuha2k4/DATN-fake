import { useEffect, useMemo, useRef, useState } from 'react'
import { MessageSquare, Mic, MicOff, X } from 'lucide-react'
import { useWebVoice } from '../voice/webVoice'
import { type VoiceResult, type VoiceState } from '../voice/voiceTransport'
import {
  finAiAgentApi,
  type FinAiActionResponse,
  type FinAiClarification,
  type FinAiSelection,
} from '../api/finAiAgentApi'
import { FinAiActionCard } from './FinAiActionCard'
import { FinAiChoices } from './FinAiChoices'
import { FormattedMarkdown } from './FormattedMarkdown'
import { notifyFinAiActionCompleted } from '../../core/utils/finaiSyncEvents'
import { getStoredUser } from '../../auth/api/authApi'
import voiceReadyImg from '../../../assets/voice/voice-ready.png'
import voiceListeningImg from '../../../assets/voice/voice-listening.png'
import voiceProcessingImg from '../../../assets/voice/voice-processing.png'
import voiceSpeakingImg from '../../../assets/voice/voice-speaking.png'
import './MiniVoiceDock.css'

interface MiniVoiceDockProps {
  isOpen: boolean
  onClose: () => void
  onOpenFullPage: () => void
}

interface DockMessage {
  id: string
  author: 'user' | 'assistant'
  text: string
  actions?: FinAiActionResponse[]
  clarification?: FinAiClarification | null
}

const voiceMascots: Record<VoiceState, string> = {
  idle: voiceReadyImg,
  connecting: voiceReadyImg,
  listening: voiceReadyImg,
  recording: voiceListeningImg,
  processing: voiceProcessingImg,
  speaking: voiceSpeakingImg,
  interrupted: voiceReadyImg,
  error: voiceReadyImg,
}

const stateLabels: Record<VoiceState, string> = {
  idle: 'Sẵn sàng',
  connecting: 'Đang kết nối…',
  listening: 'Sẵn sàng',
  recording: 'Đang nghe bạn…',
  processing: 'FinAI đang xử lý…',
  speaking: 'FinAI đang trả lời…',
  interrupted: 'Đã ngắt lời',
  error: 'Gián đoạn — bấm để thử lại',
}

export function MiniVoiceDock({ isOpen, onClose, onOpenFullPage }: MiniVoiceDockProps) {
  const storedUser = getStoredUser()
  const isChildAccount = Boolean(storedUser?.childAccount && storedUser?.childWalletGroupId)

  const [conversationId, setConversationId] = useState<string | null>(null)
  const [actionProcessingId, setActionProcessingId] = useState<string | null>(null)
  const [choiceBusy, setChoiceBusy] = useState(false)
  const [messages, setMessages] = useState<DockMessage[]>(() => [
    {
      id: 'welcome',
      author: 'assistant',
      text: isChildAccount
        ? 'Chào em! 👋 Em cần FinAI giúp gì hôm nay?'
        : 'Xin chào! 👋 Tôi có thể giúp gì cho bạn hôm nay?',
    },
  ])

  const committedTranscriptRef = useRef<string>('')
  const pollingRef = useRef<Record<string, ReturnType<typeof setInterval>>>({})

  useEffect(() => {
    return () => {
      Object.values(pollingRef.current).forEach((t) => clearInterval(t))
    }
  }, [])

  const updateActionState = (updatedAction: FinAiActionResponse) => {
    setMessages((prev) =>
      prev.map((msg) =>
        msg.actions
          ? {
              ...msg,
              actions: msg.actions.map((act) =>
                act.actionId === updatedAction.actionId ? updatedAction : act,
              ),
            }
          : msg,
      ),
    )
  }

  const startPollingAction = (actionId: string) => {
    if (pollingRef.current[actionId]) return
    let pollCount = 0
    const timer = setInterval(async () => {
      pollCount++
      try {
        const updated = await finAiAgentApi.getAction(actionId)
        updateActionState(updated)
        if (updated.status !== 'EXECUTING' && updated.status !== 'CONFIRMED') {
          clearInterval(timer)
          delete pollingRef.current[actionId]
          if (updated.status === 'COMPLETED') {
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
      if (pollCount >= 15) {
        clearInterval(timer)
        delete pollingRef.current[actionId]
      }
    }, 2000)
    pollingRef.current[actionId] = timer
  }

  const handleConfirmAction = async (actionId: string) => {
    setActionProcessingId(actionId)
    try {
      const res = await finAiAgentApi.confirmAction(actionId)
      updateActionState(res)
      if (res.status === 'COMPLETED') {
        notifyFinAiActionCompleted({
          toolName: res.toolName,
          actionId: res.actionId,
          result: res.result,
        })
      } else if (res.status === 'EXECUTING' || res.status === 'CONFIRMED') {
        startPollingAction(actionId)
      }
    } catch {
      try {
        const recovered = await finAiAgentApi.getAction(actionId)
        updateActionState(recovered)
        if (recovered.status === 'COMPLETED') {
          notifyFinAiActionCompleted({
            toolName: recovered.toolName,
            actionId: recovered.actionId,
            result: recovered.result,
          })
        }
      } catch {
        // Ignored
      }
    } finally {
      setActionProcessingId(null)
    }
  }

  const handleCancelAction = async (actionId: string) => {
    setActionProcessingId(actionId)
    try {
      const res = await finAiAgentApi.cancelAction(actionId)
      updateActionState(res)
    } catch {
      // Ignored
    } finally {
      setActionProcessingId(null)
    }
  }

  const handleSelectChoice = async (label: string, selection?: FinAiSelection) => {
    if (choiceBusy) return
    setChoiceBusy(true)
    setMessages((prev) => [...prev, { id: `u-${Date.now()}`, author: 'user' as const, text: label }].slice(-6))
    try {
      const res = await finAiAgentApi.sendMessage(label, conversationId ?? undefined, undefined, undefined, selection)
      if (res.conversationId) setConversationId(res.conversationId)
      setMessages((prev) =>
        [
          ...prev,
          {
            id: `a-${Date.now() + 1}`,
            author: 'assistant' as const,
            text: res.message,
            actions: res.actions,
            clarification: res.clarification,
          },
        ].slice(-6),
      )
    } catch {
      setMessages((prev) =>
        [
          ...prev,
          {
            id: `err-${Date.now()}`,
            author: 'assistant' as const,
            text: 'Không thể gửi lựa chọn. Bạn thử lại nhé.',
          },
        ].slice(-6),
      )
    } finally {
      setChoiceBusy(false)
    }
  }

  const voice = useWebVoice(
    () => {},
    (transcript: string, result: VoiceResult) => {
      if (result.conversationId) setConversationId(result.conversationId)
      const cleanTranscript = transcript.trim()
      committedTranscriptRef.current = cleanTranscript
      const actions = (result.actions as FinAiActionResponse[] | undefined) ?? []
      const clarification = (result.clarification as FinAiClarification | null | undefined) ?? null
      setMessages((prev) => {
        const next = [...prev]
        if (cleanTranscript) {
          next.push({ id: `u-${Date.now()}`, author: 'user', text: cleanTranscript })
        }
        if (result.message || actions.length || clarification) {
          next.push({
            id: `a-${Date.now() + 1}`,
            author: 'assistant',
            text: result.message || '',
            actions,
            clarification,
          })
        }
        return next.slice(-6)
      })
    },
  )

  useEffect(() => {
    if (isOpen) {
      committedTranscriptRef.current = ''
      voice.start('conversation', conversationId)
      return () => {
        voice.stop()
      }
    }
    voice.stop()
    return undefined
  }, [isOpen])

  const visibleMessages = useMemo(() => {
    const live = voice.transcript.trim()
    const list = [...messages]
    if (live && live !== committedTranscriptRef.current && (voice.state === 'recording' || voice.state === 'processing')) {
      list.push({ id: 'live-transcript', author: 'user', text: live })
    }
    return list.slice(-2)
  }, [messages, voice.transcript, voice.state])

  if (!isOpen) return null

  const isWaveActive = voice.state === 'recording' || voice.state === 'speaking'
  const mascotSrc = voiceMascots[voice.state]

  return (
    <aside className="mini-voice-dock" aria-label="Trợ lý giọng nói FinAI">
      <button
        type="button"
        className="mini-voice-close"
        onClick={() => {
          voice.stop()
          onClose()
        }}
        title="Đóng trợ lý Voice"
        aria-label="Đóng trợ lý Voice"
      >
        <X size={15} />
      </button>

      <div className="mini-voice-messages" aria-live="polite">
        {visibleMessages.map((msg) => (
          <div key={msg.id} className={`mini-voice-bubble-row is-${msg.author}`}>
            <div className={`mini-voice-bubble is-${msg.author}`}>
              {msg.author === 'assistant' ? <FormattedMarkdown content={msg.text} /> : <span>{msg.text}</span>}
              {msg.clarification && (
                <FinAiChoices
                  key={msg.clarification.draftId}
                  clarification={msg.clarification}
                  disabled={choiceBusy || visibleMessages.at(-1)?.id !== msg.id}
                  onSelect={(text, sel) => void handleSelectChoice(text, sel)}
                />
              )}
              {msg.actions && msg.actions.length > 0 && (
                <div className="mini-voice-actions">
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
        ))}
      </div>

      {voice.notice && voice.state === 'error' && (
        <p className="mini-voice-notice" role="status">{voice.notice}</p>
      )}

      <div className="mini-voice-controls">
        <button
          type="button"
          className="mini-voice-side-btn"
          onClick={() => {
            voice.stop()
            onOpenFullPage()
          }}
          title="Mở trang AI Thông minh"
          aria-label="Mở trang AI Thông minh"
        >
          <MessageSquare size={18} />
        </button>

        <div className={`mini-voice-wave ${isWaveActive ? 'is-active' : ''}`} aria-hidden="true">
          <span /><span /><span /><span /><span />
        </div>

        <button
          type="button"
          className={`mini-voice-orb-btn is-${voice.state}`}
          onClick={() => {
            if (voice.state === 'error') {
              voice.start('conversation', conversationId)
            } else if (voice.state === 'speaking') {
              voice.interrupt()
            }
          }}
          title={voice.muted ? 'Microphone đang tắt' : stateLabels[voice.state]}
          aria-label={voice.muted ? 'Microphone đang tắt' : stateLabels[voice.state]}
        >
          <img src={mascotSrc} alt={stateLabels[voice.state]} className="mini-voice-mascot" />
        </button>

        <div className={`mini-voice-wave is-right ${isWaveActive ? 'is-active' : ''}`} aria-hidden="true">
          <span /><span /><span /><span /><span />
        </div>

        <button
          type="button"
          className={`mini-voice-side-btn ${voice.muted ? 'is-muted' : ''}`}
          onClick={voice.toggleMute}
          aria-pressed={voice.muted}
          title={voice.muted ? 'Bật mic' : 'Tắt mic'}
          aria-label={voice.muted ? 'Bật mic' : 'Tắt mic'}
        >
          {voice.muted ? <MicOff size={18} /> : <Mic size={18} />}
        </button>
      </div>

      <span className="mini-voice-state-text">
        {voice.muted ? 'Microphone đang tắt' : stateLabels[voice.state]}
      </span>
    </aside>
  )
}
