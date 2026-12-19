import React, { useEffect, useRef, useState, type ReactNode } from 'react'
import { AppState, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'
import { AudioLines, Keyboard, Mic, MicOff, PhoneOff, Square } from 'lucide-react-native'
import { createAudioPlayer, requestRecordingPermissionsAsync, setAudioModeAsync, useAudioStream } from 'expo-audio'
import { File, Paths } from 'expo-file-system'
import { API_BASE_URL, authFetch } from '../../auth/api/authApi'
import { useAppTheme } from '../../../context/ThemeContext'
import { VoiceTransport, voiceEndpoint, type VoiceMode, type VoiceResult, type VoiceState } from './voiceTransport'

type Props = {
  mode: VoiceMode
  conversationId?: string
  onClose: () => void
  onDraft: (text: string) => void
  onResult: (transcript: string, result: VoiceResult) => void
  children?: ReactNode
}

const labels: Record<VoiceState, string> = {
  idle: 'Sẵn sàng', connecting: 'Đang kết nối', listening: 'Đang lắng nghe', recording: 'Đang nghe bạn',
  processing: 'FinAI đang xử lý', speaking: 'FinAI đang nói', interrupted: 'Đã ngắt lời', error: 'Voice bị gián đoạn',
}

export default function NativeVoiceScreen({ mode, conversationId, onClose, onDraft, onResult, children }: Props) {
  const { isDark, colors } = useAppTheme()
  const insets = useSafeAreaInsets()
  const [state, setState] = useState<VoiceState>('idle')
  const [transcript, setTranscript] = useState('')
  const [reply, setReply] = useState('')
  const [notice, setNotice] = useState('')
  const [muted, setMuted] = useState(false)
  const transport = useRef<VoiceTransport | null>(null)
  const callback = useRef<((data: ArrayBuffer, rate: number, channels: number) => void) | null>(null)
  const stopOutput = useRef<(() => void) | null>(null)
  const captureVersion = useRef(0)
  const activeConversation = useRef(conversationId)
  const { stream } = useAudioStream({
    sampleRate: 16000, channels: 1, encoding: 'int16',
    onBuffer: buffer => callback.current?.(buffer.data, buffer.sampleRate, buffer.channels),
  })

  function stopPlayback() {
    stopOutput.current?.()
    stopOutput.current = null
  }

  function close() {
    ++captureVersion.current
    transport.current?.stop(false)
    transport.current = null
    onClose()
  }

  useEffect(() => {
    const sub = AppState.addEventListener('change', next => {
      if (next === 'background') {
        ++captureVersion.current
        transport.current?.stop(false)
        transport.current = null
        setState('idle')
        setMuted(false)
      }
    })
    return () => {
      sub.remove()
      ++captureVersion.current
      transport.current?.stop(false)
      stopPlayback()
    }
  }, [])

  function start() {
    transport.current?.stop(false)
    setNotice('')
    setMuted(false)
    let client: VoiceTransport
    client = new VoiceTransport({
      mode, conversationId: activeConversation.current, endpoint: voiceEndpoint(API_BASE_URL),
      ticket: async kind => {
        const response = await authFetch(API_BASE_URL + '/finai/voice/tickets?mode=' + kind, { method: 'POST' })
        if (!response.ok) throw new Error('ticket')
        return (await response.json()).ticket
      },
      capture: async consume => {
        const version = ++captureVersion.current
        if (!(await requestRecordingPermissionsAsync()).granted) throw new Error('permission')
        if (version !== captureVersion.current) throw new Error('cancelled')
        await setAudioModeAsync({ allowsRecording: true, playsInSilentMode: true, shouldPlayInBackground: false })
        if (version !== captureVersion.current) {
          void setAudioModeAsync({ allowsRecording: false }).catch(() => {})
          throw new Error('cancelled')
        }
        callback.current = consume
        try { await stream.start() } catch (error) {
          callback.current = null
          void setAudioModeAsync({ allowsRecording: false }).catch(() => {})
          throw error
        }
        return () => {
          if (callback.current === consume) callback.current = null
          try { stream.stop() } finally {
            void setAudioModeAsync({ allowsRecording: false }).catch(() => {})
          }
        }
      },
      stopPlayback,
      play: async (bytes, done, started) => {
        const file = new File(Paths.cache, 'finai-voice-' + Date.now() + '.mp3')
        let player: ReturnType<typeof createAudioPlayer> | undefined
        let subscription: { remove: () => void } | undefined
        const clean = () => {
          subscription?.remove()
          player?.remove()
          try { if (file.exists) file.delete() } catch { /* Cache eviction may already have removed it. */ }
        }
        try {
          file.create()
          file.write(bytes)
          player = createAudioPlayer(file.uri)
          subscription = player.addListener('playbackStatusUpdate', status => {
            if (stopOutput.current !== clean) return
            if (status.playing) started?.()
            if (status.didJustFinish) {
              stopPlayback()
              done()
            }
          })
          stopOutput.current = clean
          player.play()
        } catch (error) {
          stopOutput.current = null
          clean()
          throw error
        }
      },
      onState: (next, error) => {
        if (transport.current !== client) return
        setState(next)
        if (error) setNotice(error)
        else if (next === 'recording' || next === 'connecting') setNotice('')
      },
      onTranscript: text => {
        if (mode === 'input') {
          onDraft(text)
          close()
        } else setTranscript(text)
      },
      onResult: (text, result) => {
        activeConversation.current = result.conversationId
        setReply(result.message)
        onResult(text, result)
      },
      onAudioError: () => setNotice('Không phát được âm thanh. Phản hồi vẫn có ở bên dưới.'),
    })
    transport.current = client
    void client.start()
  }

  const foreground = isDark ? colors.textPrimary : '#113d2d'
  const active = !['idle', 'error'].includes(state)
  return (
    <View style={[styles.page, { backgroundColor: isDark ? colors.background : '#f5faf7',
      paddingTop: insets.top + 12, paddingBottom: Math.max(insets.bottom, 12) }]}>
      <View style={styles.header}>
        <Pressable accessibilityRole="button" accessibilityLabel="Mở bàn phím Chat" onPress={close} style={styles.back}>
          <Keyboard size={22} color={foreground} />
        </Pressable>
        <View style={styles.headerText}>
          <Text style={[styles.title, { color: foreground }]}>{mode === 'input' ? 'Nhập giọng nói' : 'Trò chuyện Voice'}</Text>
          <Text style={{ color: foreground, opacity: .75 }}>FinAI · Tài chính cá nhân</Text>
        </View>
      </View>
      <ScrollView contentContainerStyle={styles.body}>
        <View style={styles.ring}><View style={styles.orb}><AudioLines size={58} color="white" strokeWidth={1.6} /></View></View>
        <Text accessibilityLiveRegion="polite" style={[styles.status, { color: foreground }]}>{muted ? 'Microphone đang tắt' : labels[state]}</Text>
        {state === 'idle' && <Text style={[styles.guide, { color: foreground }]}>
          {mode === 'input' ? 'Văn bản sẽ xuất hiện trong ô Chat để bạn chỉnh sửa.' : 'Bật microphone để nói với FinAI.'}
        </Text>}
        {!!transcript && <View style={[styles.transcript, isDark && { backgroundColor: colors.surfaceSubtle }]}>
          <Text style={{ color: foreground, fontWeight: '700' }}>Bạn vừa nói</Text>
          <Text style={{ color: foreground, lineHeight: 22 }}>{transcript}</Text>
        </View>}
        {!!reply && <View style={styles.response}><Text style={{ color: foreground, lineHeight: 23 }}>{reply}</Text>{children}</View>}
        {!!notice && <Text accessibilityLiveRegion="polite" style={[styles.notice, { color: isDark ? '#ffc59b' : '#963e21' }]}>{notice}</Text>}
      </ScrollView>
      <View style={styles.controls}>
        {!active ? (
          <Pressable accessibilityRole="button" style={[styles.mainButton, styles.start]} onPress={start}>
            <Mic size={20} color="white" /><Text style={styles.mainLabel}>{state === 'error' ? 'Kết nối lại' : 'Bật microphone'}</Text>
          </Pressable>
        ) : (
          <>
            {mode === 'conversation' && <Pressable accessibilityRole="button" accessibilityState={{ selected: muted }} style={styles.control}
              onPress={() => { transport.current?.setMuted(!muted); setMuted(!muted) }}>
              {muted ? <MicOff size={22} color={foreground} /> : <Mic size={22} color={foreground} />}
              <Text style={{ color: foreground }}>{muted ? 'Bật mic' : 'Tắt mic'}</Text>
            </Pressable>}
            <Pressable accessibilityRole="button" style={styles.mainButton}
              onPress={mode === 'input' ? () => transport.current?.finishInput() : close}
              disabled={mode === 'input' && ['connecting', 'processing'].includes(state)}>
              {mode === 'input' ? <Square size={17} color="white" /> : <PhoneOff size={20} color="white" />}
              <Text style={styles.mainLabel}>{mode === 'input' ? 'Dừng ghi' : 'Kết thúc'}</Text>
            </Pressable>
            {mode === 'conversation' && <Pressable accessibilityRole="button" style={styles.control} onPress={() => transport.current?.interrupt()}>
              <Square size={20} color={foreground} /><Text style={{ color: foreground }}>Ngắt lời</Text>
            </Pressable>}
          </>
        )}
      </View>
    </View>
  )
}

const styles = StyleSheet.create({
  page: { flex: 1, paddingHorizontal: 18 },
  header: { flexDirection: 'row', alignItems: 'center', gap: 13, paddingBottom: 12 },
  back: { width: 46, height: 46, borderRadius: 14, borderWidth: 1, borderColor: '#a3c7b3', alignItems: 'center', justifyContent: 'center' },
  headerText: { flex: 1, gap: 3 },
  title: { fontSize: 22, fontWeight: '700', letterSpacing: -.6 },
  body: { flexGrow: 1, alignItems: 'center', paddingVertical: 26, gap: 15 },
  ring: { width: 172, height: 172, borderRadius: 86, backgroundColor: '#e1f4e9', borderWidth: 1, borderColor: '#c3e7d4', alignItems: 'center', justifyContent: 'center' },
  orb: { width: 122, height: 122, borderRadius: 61, backgroundColor: '#088553', alignItems: 'center', justifyContent: 'center' },
  status: { textAlign: 'center', fontSize: 23, fontWeight: '700', letterSpacing: -.5 },
  guide: { textAlign: 'center', opacity: .8, marginHorizontal: 16 },
  transcript: { width: '100%', padding: 15, gap: 5, borderRadius: 14, backgroundColor: '#dff3e7' },
  response: { width: '100%', gap: 10, paddingHorizontal: 6 },
  notice: { textAlign: 'center', lineHeight: 20 },
  controls: { flexDirection: 'row', justifyContent: 'center', gap: 10, alignItems: 'center', minHeight: 70 },
  control: { minWidth: 72, minHeight: 54, alignItems: 'center', justifyContent: 'center', gap: 5 },
  mainButton: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 7, minHeight: 54,
    borderRadius: 15, paddingHorizontal: 14, backgroundColor: '#b82d3c' },
  start: { backgroundColor: '#087248', minWidth: 190 },
  mainLabel: { color: 'white', fontWeight: '700' },
})
