import { useCallback, useEffect, useRef, useState } from 'react'
import { Mic, MicOff, PhoneOff, Square } from 'lucide-react'
import { api } from '../../core/api/api'
import { VoiceTransport, voiceEndpoint, type VoiceMode, type VoiceResult, type VoiceState } from './voiceTransport'
import voiceReadyImg from '../../../assets/voice/voice-ready.png'
import voiceListeningImg from '../../../assets/voice/voice-listening.png'
import voiceProcessingImg from '../../../assets/voice/voice-processing.png'
import voiceSpeakingImg from '../../../assets/voice/voice-speaking.png'
import './finaiVoice.css'

export const voiceEnabled = import.meta.env.VITE_FINAI_VOICE_ENABLED === 'true'

class BrowserVoiceAudio {
  private context?: AudioContext
  private playing?: AudioBufferSourceNode
  private stopPcm?: () => void
  private revision = 0

  async capture(onBuffer: (audio: ArrayBuffer, rate: number, channels: number) => void) {
    const context = new AudioContext()
    this.context = context
    let stream: MediaStream | undefined
    const release = () => {
      stream?.getTracks().forEach(track => track.stop())
      if (this.context === context) this.context = undefined
      void context.close().catch(() => {})
    }
    try {
      const resumed = context.resume()
      stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true }
      })
      await resumed
      await context.audioWorklet.addModule(new URL('./voiceCapture.worklet.js', import.meta.url))
      const source = context.createMediaStreamSource(stream)
      const sink = new AudioWorkletNode(context, 'finai-pcm', { numberOfOutputs: 0 })
      sink.port.onmessage = event => onBuffer(event.data as ArrayBuffer, context.sampleRate, 1)
      source.connect(sink)
      return () => { sink.port.close(); source.disconnect(); release() }
    } catch (error) {
      release()
      throw error
    }
  }

  async play(bytes: Uint8Array, done: () => void, started?: () => void) {
    const context = this.context
    if (!context || context.state !== 'running') throw new Error('audio_context_unavailable')
    const revision = ++this.revision
    const audio = await context.decodeAudioData(Uint8Array.from(bytes).buffer)
    if (revision !== this.revision || context !== this.context) return
    const player = context.createBufferSource()
    player.buffer = audio
    player.connect(context.destination)
    this.playing = player
    player.onended = () => {
      player.disconnect()
      if (this.playing === player) this.playing = undefined
      done()
    }
    player.start()
    started?.()
  }

  stopPlayback() {
    this.revision++
    this.stopPcm?.()
    this.stopPcm = undefined
    this.playing?.stop()
    this.playing = undefined
  }

  openPcm(done: () => void, started: () => void) {
    const context = this.context
    if (!context || context.state !== 'running') throw new Error('audio_context_unavailable')
    const rate = 24000
    const block = new Int16Array(2880)
    const sources = new Set<AudioBufferSourceNode>()
    let queuedUntil = 0
    let used = 0
    let received = 0
    let ended = false
    let startTimer: ReturnType<typeof setTimeout> | undefined
    let startedOnce = false
    this.stopPcm = () => {
      clearTimeout(startTimer)
      for (const source of sources) {
        source.onended = null
        source.stop()
        source.disconnect()
      }
      sources.clear()
    }
    const schedule = () => {
      if (!used) return
      const audio = context.createBuffer(1, used, rate)
      const channel = audio.getChannelData(0)
      for (let i = 0; i < used; i++) channel[i] = block[i] / 32768
      const source = context.createBufferSource()
      source.buffer = audio
      source.connect(context.destination)
      const at = queuedUntil > context.currentTime ? queuedUntil : context.currentTime + .045
      queuedUntil = at + audio.duration
      used = 0
      sources.add(source)
      source.onended = () => {
        source.disconnect()
        sources.delete(source)
        if (ended && !sources.size) done()
      }
      source.start(at)
      if (!startedOnce) {
        startedOnce = true
        startTimer = setTimeout(started, Math.ceil((at - context.currentTime) * 1000))
      }
    }
    return {
      write: (bytes: Uint8Array) => {
        if (ended || !bytes.byteLength || bytes.byteLength % 2) throw new Error('invalid_pcm')
        received += bytes.byteLength
        if (received > 2880000) throw new Error('audio_limit')
        const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
        for (let i = 0; i < bytes.byteLength; i += 2) {
          block[used++] = view.getInt16(i, true)
          if (used === block.length) schedule()
        }
      },
      finish: () => {
        if (ended || !received) throw new Error('invalid_pcm')
        schedule()
        ended = true
        if (!sources.size) done()
      }
    }
  }
}

export function useWebVoice(onDraft: (text: string) => void, onResult: (transcript: string, result: VoiceResult) => void) {
  const transport = useRef<VoiceTransport | null>(null)
  const [mode, setMode] = useState<VoiceMode | null>(null)
  const [state, setState] = useState<VoiceState>('idle')
  const [notice, setNotice] = useState('')
  const [transcript, setTranscript] = useState('')
  const [muted, setMuted] = useState(false)
  const stop = useCallback(() => {
    transport.current?.stop()
    transport.current = null
    setMode(null)
    setState('idle')
    setMuted(false)
    setNotice('')
  }, [])

  useEffect(() => {
    if (mode !== 'input') return
    const hidden = () => { if (document.hidden) stop() }
    document.addEventListener('visibilitychange', hidden)
    return () => document.removeEventListener('visibilitychange', hidden)
  }, [mode, stop])

  useEffect(() => {
    return () => {
      transport.current?.stop(false)
      transport.current = null
    }
  }, [])

  function start(next: VoiceMode, conversationId?: string | null) {
    stop()
    setMode(next)
    setTranscript('')
    const audio = new BrowserVoiceAudio()
    let client: VoiceTransport
    client = new VoiceTransport({
      mode: next, conversationId,
      endpoint: voiceEndpoint(import.meta.env.VITE_API_URL || '/api/v1', window.location.origin),
      ticket: async mode => {
        const response = await api.post<{ ticket: string }>('/finai/voice/tickets', null, { params: { mode } })
        return response.data.ticket
      },
      capture: callback => audio.capture(callback),
      play: (bytes, done, started) => audio.play(bytes, done, started),
      openPcm: (done, started) => audio.openPcm(done, started),
      stopPlayback: () => audio.stopPlayback(),
      onState: (value, error) => {
        if (transport.current !== client) return
        setState(value)
        if (error) setNotice(error)
        else if (value === 'connecting' || value === 'recording') setNotice('')
        if (value === 'idle' && next === 'input') setMode(null)
      },
      onTranscript: raw => {
        setTranscript(raw)
        if (next === 'input') onDraft(raw)
      },
      onResult,
      onAudioError: () => setNotice('Không phát được âm thanh. Bạn vẫn có thể đọc phản hồi.')
    })
    transport.current = client
    void client.start()
  }

  return { mode, state, notice, transcript, muted, start, stop,
    finish: () => transport.current?.finishInput(),
    interrupt: () => transport.current?.interrupt(),
    toggleMute: () => {
      transport.current?.setMuted(!muted)
      setMuted(!muted)
    } }
}

const labels: Record<VoiceState, string> = {
  idle: 'Sẵn sàng', connecting: 'Đang kết nối', listening: 'Đang lắng nghe', recording: 'Đang nghe bạn',
  processing: 'FinAI đang xử lý', speaking: 'FinAI đang nói', interrupted: 'Đã ngắt lời', error: 'Voice bị gián đoạn'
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

export function VoicePanel({ voice, reconnect }: { voice: ReturnType<typeof useWebVoice>; reconnect: () => void }) {
  const mascotSrc = voiceMascots[voice.state]
  return (
    <section className="finai-voice-panel" aria-labelledby="finai-voice-title">
      <header className="finai-voice-heading">
        <h2 id="finai-voice-title">Trò chuyện với FinAI</h2>
        <span className="finai-voice-connection" aria-live="polite"><i />{voice.state === 'error' ? 'Có gián đoạn' : voice.state === 'connecting' ? 'Đang mở phiên' : 'Đã kết nối'}</span>
      </header>
      <div className="finai-voice-focus">
        <div className={`finai-voice-ring is-${voice.state}`}>
          <div className="finai-voice-mascot-wrap">
            <img src={mascotSrc} alt={labels[voice.state]} className="finai-voice-mascot-img" />
          </div>
        </div>
        <p className="finai-voice-status">{voice.muted ? 'Microphone đang tắt' : labels[voice.state]}</p>
        {voice.transcript && <div className="finai-voice-transcript"><Mic size={17} /><div><small>Bạn vừa nói</small><p>{voice.transcript}</p></div></div>}
        {voice.notice && <p role="status" className="finai-voice-error">{voice.notice}</p>}
        {voice.state === 'error' && <button type="button" className="finai-voice-retry" onClick={reconnect}>Kết nối lại</button>}
      </div>
      <div className="finai-voice-controls">
        <button type="button" onClick={voice.toggleMute} aria-pressed={voice.muted}>
          <span>{voice.muted ? <MicOff size={21} /> : <Mic size={21} />}</span>{voice.muted ? 'Bật mic' : 'Tắt mic'}
        </button>
        <button type="button" className="finai-voice-end" onClick={voice.stop}><span><PhoneOff size={21} /></span>Kết thúc</button>
        <button type="button" onClick={voice.interrupt}><span><Square size={17} /></span>Ngắt lời</button>
      </div>
    </section>
  )
}
