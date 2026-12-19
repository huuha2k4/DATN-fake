/** FinAI Voice v1 PCM framing and socket lifecycle shared by both clients. */
export type VoiceMode = 'input' | 'conversation'
export type VoiceState = 'idle' | 'connecting' | 'listening' | 'recording' | 'processing' | 'speaking' | 'interrupted' | 'error'
export type VoiceResult = { conversationId: string; message: string; type?: string; actions?: unknown[]; clarification?: unknown }
type Event = {
  type: string; mode?: string; epoch?: number; nonce?: number; state?: string; turn_id?: number
  generation?: number; text?: string; data?: string; chat?: VoiceResult; code?: string
  segment?: number; segmentedAudio?: boolean
  pcmPlayback?: boolean; format?: string
}
type Options = {
  mode: VoiceMode
  conversationId?: string | null
  endpoint: string
  ticket: (mode: VoiceMode) => Promise<string>
  capture: (onBuffer: (data: ArrayBuffer, rate: number, channels: number) => void) => Promise<() => void>
  play: (bytes: Uint8Array, done: () => void, started?: () => void) => Promise<void>
  openPcm?: (done: () => void, started: () => void) => PcmOutput
  stopPlayback: () => void
  onState: (state: VoiceState, error?: string) => void
  onTranscript: (text: string) => void
  onResult: (string: string, chat: VoiceResult) => void
  onAudioError: () => void
}

type AudioSegment = { index: number; audio: Uint8Array }
type PcmOutput = { write: (bytes: Uint8Array) => void; finish: () => void }

export function voiceEndpoint(base: string, origin?: string) {
  const url = new URL(base, origin)
  if (url.protocol !== 'http:' && url.protocol !== 'https:') throw new Error('invalid_url')
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
  url.pathname = url.pathname.replace(/\/api\/v1\/?$/, '').replace(/\/$/, '') + '/ws/voice'
  url.search = ''
  url.hash = ''
  url.username = ''
  url.password = ''
  return url.toString()
}

export class PcmFrames {
  private frame = new Int16Array(512)
  private position = 0
  private remaining = 1
  private accumulated = 0

  reset() {
    this.position = 0
    this.remaining = 1
    this.accumulated = 0
  }

  push(data: ArrayBuffer, rate: number, channels: number, muted: boolean, emit: (frame: Int16Array) => void) {
    if (!Number.isFinite(rate) || rate < 8000 || rate > 192000 || channels < 1 || channels > 8) return
    const samples = new Int16Array(data)
    const step = 16000 / rate
    for (let index = 0; index + channels <= samples.length; index += channels) {
      let mono = 0
      if (!muted) for (let c = 0; c < channels; c++) mono += samples[index + c] / channels
      let weight = step
      while (weight > 1e-9) {
        const used = Math.min(weight, this.remaining)
        this.accumulated += mono * used
        this.remaining -= used
        weight -= used
        if (this.remaining < 1e-9) {
          this.frame[this.position++] = Math.round(this.accumulated)
          this.remaining = 1
          this.accumulated = 0
          if (this.position === this.frame.length) {
            emit(this.frame)
            this.position = 0
          }
        }
      }
    }
  }
}

export class VoiceTransport {
  private ws?: WebSocket
  private release?: () => void
  private timer?: ReturnType<typeof setTimeout>
  private frames = new PcmFrames()
  private sequence = 0
  private epoch = 0
  private running = true
  private ready = false
  private muted = false
  private finishing = false
  private latest = 0
  private current?: { turn_id: number; generation: number }
  private transcripts = new Map<number, string>()
  private discarded = new Set<number>()
  private chunks: Uint8Array[] = []
  private audioBytes = 0
  private playbackVersion = 0
  private audioFailed = false
  private segmented = false
  private pcmEnabled = false
  private pcm?: PcmOutput
  private nextSegment = 1
  private playing = false
  private waiting?: { index: number; audio: Uint8Array }

  private options: Options

  constructor(options: Options) {
    this.options = options
  }

  async start() {
    this.options.onState('connecting')
    try {
      const release = await this.options.capture((data, rate, channels) => {
        if (!this.ready || !this.running) return
        this.frames.push(data, rate, channels, this.muted || this.finishing, frame => this.sendFrame(frame))
      })
      if (!this.running) return release()
      this.release = release
      const ticket = await this.options.ticket(this.options.mode)
      if (!this.running) return
      if (!/^[A-Za-z0-9_-]{43}$/.test(ticket)) throw new Error('ticket')
      const socket = new WebSocket(this.options.endpoint, ['finai.voice.v1', 'ticket.' + ticket])
      this.ws = socket
      socket.onmessage = event => this.receive(event.data)
      socket.onerror = () => this.fail('Không thể kết nối Voice. Hãy thử kết nối lại.')
      socket.onclose = () => this.fail('Phiên Voice đã ngắt. Hãy kết nối lại để tiếp tục.')
      this.timer = setTimeout(() => this.fail('Voice chưa sẵn sàng. Hãy thử lại.'), 10000)
    } catch (error) {
      if (!this.running) return
      const denied = error instanceof Error && ['permission', 'NotAllowedError', 'SecurityError'].includes(error.message === 'permission' ? 'permission' : error.name)
      this.fail(denied ? 'Hãy cấp quyền microphone rồi thử lại.' : 'Không thể khởi động Voice. Hãy kiểm tra microphone và kết nối.')
    }
  }

  private sendFrame(samples: Int16Array) {
    const socket = this.ws
    if (socket?.readyState !== WebSocket.OPEN) return
    if (socket.bufferedAmount > 32768) return this.fail('Kết nối chậm. Hãy kết nối lại để tiếp tục.')
    const buffer = new ArrayBuffer(12 + samples.byteLength)
    const view = new DataView(buffer)
    view.setUint32(0, this.epoch, true)
    view.setUint32(4, this.sequence++, true)
    view.setUint16(8, samples.length, true)
    for (let i = 0; i < samples.length; i++) view.setInt16(12 + i * 2, samples[i], true)
    try { socket.send(buffer) } catch { this.fail('Kết nối Voice đã ngắt.') }
  }

  private send(message: object) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      try { this.ws.send(JSON.stringify(message)) } catch { this.fail('Kết nối Voice đã ngắt.') }
    }
  }

  private setReady() {
    clearTimeout(this.timer)
    this.ready = true
    this.options.onState('listening')
  }

  private resetPlayback() {
    this.playbackVersion++
    this.chunks = []
    this.audioBytes = 0
    this.pcm = undefined
    this.nextSegment = 1
    this.playing = false
    this.waiting = undefined
    this.options.stopPlayback()
  }

  private receive(data: unknown) {
    if (!this.running || typeof data !== 'string' || data.length > 100_000) return
    let event: Event
    try { event = JSON.parse(data) } catch { return this.fail('Phản hồi Voice không hợp lệ.') }
    if (!event || typeof event.type !== 'string') return
    const id = event.turn_id ?? 0
    if (event.type === 'session.ready') {
      if (event.mode !== this.options.mode) return this.fail('Chế độ Voice này chưa sẵn sàng.')
      this.epoch = event.epoch ?? 0
      this.segmented = this.options.mode === 'conversation' && event.segmentedAudio === true
      this.pcmEnabled = this.segmented && event.pcmPlayback === true && !!this.options.openPcm
      if (this.options.mode === 'conversation') this.send({ type: 'chat.bind', conversationId: this.options.conversationId ?? null,
        ...(this.segmented ? { segmentedAudio: true } : {}),
        ...(this.pcmEnabled ? { pcmPlayback: true } : {}) })
      else this.setReady()
    } else if (event.type === 'session.ping') {
      this.send({ type: 'session.pong', nonce: event.nonce })
    } else if (event.type === 'chat.bound') {
      this.setReady()
    } else if (event.type === 'chat.bind_rejected') {
      this.fail('Không thể mở hội thoại này. Hãy chọn lại hội thoại.')
    } else if (event.type === 'turn.started') {
      if (id <= this.latest || !event.generation) return
      this.resetPlayback()
      this.audioFailed = false
      this.latest = id
      if (id > 32) this.discarded.delete(id - 32)
      this.current = { turn_id: id, generation: event.generation }
      this.options.onState('recording')
    } else if (event.type === 'play.stop' || event.type === 'turn.interrupted' || event.type === 'turn.cancelled') {
      this.discarded.add(id)
      this.transcripts.delete(id)
      if (id >= this.latest) {
        this.resetPlayback()
        if (this.segmented && event.type === 'play.stop') {
          this.send({ type: 'play.stopped', turn_id: id, generation: event.generation })
        }
        this.current = undefined
        this.options.onState('interrupted')
      }
      if ((event.epoch ?? 0) > this.epoch) {
        this.epoch = event.epoch!
        this.sequence = 0
        this.frames.reset()
      }
    } else if (!this.discarded.has(id)) {
      if (event.type === 'turn.ended' && id === this.latest) this.options.onState('processing')
      if (event.type === 'turn.transcript' && typeof event.text === 'string') {
        this.options.onTranscript(event.text)
        if (this.options.mode === 'input') return this.stop()
        this.transcripts.set(id, event.text)
        if (this.transcripts.size > 8) this.transcripts.delete(this.transcripts.keys().next().value!)
      }
      if (event.type === 'turn.chat_result' && event.chat && typeof event.chat.message === 'string') {
        this.options.onResult(this.transcripts.get(id) ?? '', event.chat)
        this.transcripts.delete(id)
      }
      if (id === this.latest && event.generation === this.current?.generation) {
        this.handleOutput(event)
      }
    }
  }

  private handleOutput(event: Event) {
    if (event.type === 'play.unavailable') {
      this.resetPlayback()
      if (!this.audioFailed) this.options.onAudioError()
      this.options.onState('listening')
    } else if (event.type === 'play.audio' && typeof event.data === 'string' && !this.audioFailed) {
      if (this.segmented && event.segment !== this.nextSegment) return
      try {
        const bytes = Uint8Array.from(atob(event.data), char => char.charCodeAt(0))
        if (event.format === 'pcm') {
          if (!this.pcmEnabled || this.audioBytes || this.waiting) return this.rejectAudio()
          this.pcm ??= this.startPcm(this.nextSegment)
          this.pcm.write(bytes)
          return
        }
        if (this.pcm) return this.rejectAudio()
        if (this.audioBytes + bytes.length > 1048576) throw new Error('audio_limit')
        this.audioBytes += bytes.length
        this.chunks.push(bytes)
      } catch {
        if (this.segmented) return this.rejectAudio()
        this.audioFailed = true
        this.resetPlayback()
        this.options.onAudioError()
      }
    } else if (this.segmented && event.type === 'play.segment_ready' && event.segment === this.nextSegment && !this.audioFailed) {
      if (this.pcm) {
        this.nextSegment++
        try { this.pcm.finish() } catch { this.rejectAudio() }
        return
      }
      if (!this.audioBytes || this.waiting) return this.rejectAudio()
      const next = { index: this.nextSegment++, audio: this.takeAudio() }
      if (this.playing) this.waiting = next
      else this.playSegment(next)
    } else if (this.segmented && event.type === 'play.completed') {
      this.options.onState('listening')
    } else if (!this.segmented && event.type === 'play.completed' && this.audioBytes && !this.audioFailed) {
      const audio = this.takeAudio()
      const version = this.playbackVersion
      const done = () => {
        if (this.running && this.playbackVersion === version) this.options.onState('listening')
      }
      this.options.onState('speaking')
      void this.options.play(audio, done).catch(() => {
        if (this.running && version === this.playbackVersion) this.options.onAudioError()
        done()
      })
    } else if (event.type === 'turn.completed' && !this.segmented) {
      this.options.onState('listening')
    } else if (this.segmented && event.type === 'turn.state' && event.state === 'SPEAKING') {
      this.options.onState('speaking')
    } else if (['turn.error', 'turn.chat_error', 'turn.dropped'].includes(event.type)) {
      this.options.onState('error', event.code === 'busy' ? 'Voice đang bận. Hãy nói lại sau.' : 'Không xử lý được lượt này. Bạn có thể nói lại.')
      if (this.options.mode === 'input') this.stop(false)
    }
  }

  private takeAudio() {
    const audio = new Uint8Array(this.audioBytes)
    let offset = 0
    for (const chunk of this.chunks) { audio.set(chunk, offset); offset += chunk.length }
    this.chunks = []
    this.audioBytes = 0
    return audio
  }

  private startPcm(index: number) {
    const version = this.playbackVersion
    const current = this.current
    const acknowledge = (type: 'play.started' | 'play.finished') => {
      if (!this.running || this.playbackVersion !== version || this.current !== current) return
      this.send({ type, ...current, segment: index })
      if (type === 'play.finished') this.playing = false
    }
    this.playing = true
    this.options.onState('speaking')
    return this.options.openPcm!(() => acknowledge('play.finished'), () => acknowledge('play.started'))
  }

  private rejectAudio() {
    this.audioFailed = true
    this.resetPlayback()
    if (this.current) this.send({ type: 'turn.cancel', ...this.current })
    this.options.onAudioError()
    this.options.onState('listening')
  }

  private playSegment(segment: AudioSegment) {
    const version = this.playbackVersion
    const current = this.current
    const live = () => this.running && this.playbackVersion === version && this.current === current
    let finished = false
    let started = false
    this.playing = true
    this.options.onState('speaking')
    const done = () => {
      if (finished || !live()) return
      finished = true
      this.send({ type: 'play.finished', ...current, segment: segment.index })
      this.playing = false
      const next = this.waiting
      this.waiting = undefined
      if (next) this.playSegment(next)
    }
    const onStart = () => {
      if (started || !live()) return
      started = true
      this.send({ type: 'play.started', ...current, segment: segment.index })
    }
    void this.options.play(segment.audio, done, onStart).catch(() => {
      if (live() && !finished) this.rejectAudio()
    })
  }

  setMuted(muted: boolean) { this.muted = muted }

  finishInput() {
    if (this.options.mode !== 'input' || !this.ready || this.finishing) return
    this.finishing = true
    this.options.onState('processing')
    this.timer = setTimeout(() => this.fail('Chưa nhận được lời nói. Hãy thử ghi lại.'), 16000)
  }

  interrupt() {
    if (!this.current) return
    this.discarded.add(this.current.turn_id)
    this.resetPlayback()
    this.send({ type: 'turn.cancel', ...this.current })
    this.options.onState('interrupted')
  }

  private fail(message: string) {
    if (!this.running) return
    this.stop(false)
    this.options.onState('error', message)
  }

  stop(notify = true) {
    if (!this.running) return
    this.running = false
    this.ready = false
    clearTimeout(this.timer)
    try { this.release?.() } catch { /* A native recorder may already be closed. */ }
    try { this.resetPlayback() } finally {
      this.transcripts.clear()
      this.ws?.close()
    }
    if (notify) this.options.onState('idle')
  }
}
