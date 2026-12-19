class FinAiPcmCapture extends AudioWorkletProcessor {
  process(inputs) {
    const input = inputs[0]
    if (!input?.length || !input[0].length) return true
    const pcm = new Int16Array(input[0].length)
    for (let i = 0; i < pcm.length; i++) {
      let value = 0
      for (const channel of input) value += channel[i] / input.length
      value = Math.max(-1, Math.min(1, value))
      pcm[i] = Math.round(value * (value < 0 ? 32768 : 32767))
    }
    this.port.postMessage(pcm.buffer, [pcm.buffer])
    return true
  }
}

registerProcessor('finai-pcm', FinAiPcmCapture)
