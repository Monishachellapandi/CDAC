import { useEffect, useMemo, useRef, useState } from 'react'
import { Alert, Avatar, Box, Chip, CircularProgress, FormControlLabel, IconButton, Paper, Stack, Switch, TextField, ToggleButton, ToggleButtonGroup, Tooltip, Typography } from '@mui/material'
import SendIcon from '@mui/icons-material/Send'
import MicIcon from '@mui/icons-material/Mic'
import StopIcon from '@mui/icons-material/Stop'
import KeyboardIcon from '@mui/icons-material/Keyboard'
import RecordVoiceOverIcon from '@mui/icons-material/RecordVoiceOver'
import SmartToyIcon from '@mui/icons-material/SmartToy'
import api, { errorMessage } from '../api.js'
import { coloredShadow, gradients } from '../theme.js'

const Recognition = typeof window !== 'undefined' ? window.SpeechRecognition || window.webkitSpeechRecognition : null
const newSession = () => `web-${Math.random().toString(36).slice(2, 10)}`

function Bubble({ m }) {
  const mine = m.role === 'user'
  return (
    <Box sx={{ display: 'flex', justifyContent: mine ? 'flex-end' : 'flex-start', mb: 1.5, gap: 1 }}>
      {!mine && <Avatar sx={{ width: 32, height: 32, background: gradients.primary }}><SmartToyIcon fontSize="small" /></Avatar>}
      <Box sx={{ maxWidth: '75%' }}>
        <Paper elevation={0} sx={{ px: 2, py: 1.2, borderRadius: 3, whiteSpace: 'pre-wrap', bgcolor: mine ? 'transparent' : '#fff', background: mine ? gradients.info : undefined, color: mine ? '#fff' : 'text.primary', boxShadow: mine ? coloredShadow.info : '0 2px 6px rgba(0,0,0,.08)' }}>
          {m.channel === 'voice' && <RecordVoiceOverIcon sx={{ fontSize: 14, mr: 0.5, verticalAlign: 'middle', opacity: 0.7 }} />}
          {m.content}
        </Paper>
        {m.sources?.length > 0 && (
          <Stack direction="row" spacing={0.5} sx={{ mt: 0.5, flexWrap: 'wrap' }}>
            {m.sources.slice(0, 3).map((s, i) => (
              <Tooltip key={i} title={s.text}><Chip size="small" variant="outlined" label={`${s.filename} · p.${s.page}`} /></Tooltip>
            ))}
            {m.latency_ms != null && <Chip size="small" label={`${Math.round(m.latency_ms)} ms`} />}
          </Stack>
        )}
      </Box>
    </Box>
  )
}

export default function ChatPanel({ agent, height = 560 }) {
  const [mode, setMode] = useState('text')
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [voiceState, setVoiceState] = useState('idle') // idle | listening | thinking | speaking
  const [showTranscript, setShowTranscript] = useState(false)
  const [handsFree, setHandsFree] = useState(true)
  const sessionId = useMemo(newSession, [agent?.id])
  const recRef = useRef(null)
  const endRef = useRef(null)
  const activeRef = useRef(false)

  useEffect(() => {
    setMessages(agent ? [{ role: 'agent', content: agent.greeting }] : [])
    return () => { activeRef.current = false; recRef.current?.abort(); window.speechSynthesis?.cancel() }
  }, [agent])
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages, showTranscript])

  const send = async (text, channel) => {
    if (!text.trim()) return null
    setError('')
    setMessages((m) => [...m, { role: 'user', content: text, channel }])
    setBusy(true)
    try {
      const { data } = await api.post(`/api/agents/${agent.id}/chat`, { message: text, session_id: sessionId, channel })
      setMessages((m) => [...m, { role: 'agent', content: data.reply, sources: data.sources, latency_ms: data.latency_ms, channel }])
      return data.reply
    } catch (e) {
      setError(errorMessage(e))
      return null
    } finally {
      setBusy(false)
    }
  }

  const speak = (text) => new Promise((resolve) => {
    if (!window.speechSynthesis) return resolve()
    const u = new SpeechSynthesisUtterance(text)
    u.lang = agent.language || 'en-US'
    const voice = window.speechSynthesis.getVoices().find((v) => v.lang === u.lang)
    if (voice) u.voice = voice
    u.onend = resolve
    u.onerror = resolve
    window.speechSynthesis.speak(u)
  })

  const listen = () => {
    if (!Recognition) return setError('Speech recognition is not supported in this browser. Use Chrome or Edge.')
    const rec = new Recognition()
    rec.lang = agent.language || 'en-US'
    rec.interimResults = false
    rec.maxAlternatives = 1
    recRef.current = rec
    let heard = false
    rec.onresult = async (e) => {
      heard = true
      const text = e.results[0][0].transcript
      setVoiceState('thinking')
      const reply = await send(text, 'voice')
      if (reply && activeRef.current) {
        setVoiceState('speaking')
        await speak(reply)
      }
      if (activeRef.current && handsFree) listen()
      else { activeRef.current = false; setVoiceState('idle') }
    }
    rec.onerror = (e) => {
      if (e.error !== 'no-speech' && e.error !== 'aborted') setError(`Microphone error: ${e.error}`)
    }
    rec.onend = () => {
      if (!heard) { activeRef.current = false; setVoiceState('idle') }
    }
    setVoiceState('listening')
    rec.start()
  }

  const startVoice = async () => {
    activeRef.current = true
    if (messages.length === 1 && agent.greeting) {
      setVoiceState('speaking')
      await speak(agent.greeting)
    }
    if (activeRef.current) listen()
  }
  const stopVoice = () => {
    activeRef.current = false
    recRef.current?.abort()
    window.speechSynthesis?.cancel()
    setVoiceState('idle')
  }

  if (!agent) return null
  const voiceLabel = { idle: 'Tap the microphone to talk', listening: 'Listening…', thinking: 'Thinking…', speaking: `${agent.name} is speaking…` }[voiceState]

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', height }}>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 1, flexWrap: 'wrap', gap: 1 }}>
        <ToggleButtonGroup size="small" exclusive value={mode} onChange={(_, v) => { if (v) { stopVoice(); setMode(v) } }}>
          <ToggleButton value="text"><KeyboardIcon fontSize="small" sx={{ mr: 0.5 }} />Text</ToggleButton>
          <ToggleButton value="voice"><MicIcon fontSize="small" sx={{ mr: 0.5 }} />Voice</ToggleButton>
        </ToggleButtonGroup>
        {mode === 'voice' && (
          <Stack direction="row">
            <FormControlLabel control={<Switch size="small" checked={handsFree} onChange={(e) => setHandsFree(e.target.checked)} />} label="Hands-free" />
            <FormControlLabel control={<Switch size="small" checked={showTranscript} onChange={(e) => setShowTranscript(e.target.checked)} />} label="Transcript" />
          </Stack>
        )}
      </Box>
      {error && <Alert severity="error" onClose={() => setError('')} sx={{ mb: 1 }}>{error}</Alert>}

      {mode === 'voice' && (
        <Box sx={{ display: 'grid', placeItems: 'center', py: 4, flexShrink: 0 }}>
          <Box sx={{ position: 'relative' }}>
            {voiceState !== 'idle' && (
              <Box sx={{ position: 'absolute', inset: -14, borderRadius: '50%', border: '3px solid', borderColor: voiceState === 'speaking' ? '#1A73E8' : '#e91e63', animation: 'pulse 1.4s ease-out infinite', '@keyframes pulse': { '0%': { transform: 'scale(.9)', opacity: 1 }, '100%': { transform: 'scale(1.3)', opacity: 0 } } }} />
            )}
            <IconButton onClick={voiceState === 'idle' ? startVoice : stopVoice} sx={{ width: 120, height: 120, color: '#fff', background: voiceState === 'speaking' ? gradients.info : gradients.primary, boxShadow: coloredShadow.primary }}>
              {voiceState === 'thinking' ? <CircularProgress size={48} sx={{ color: '#fff' }} /> : voiceState === 'idle' ? <MicIcon sx={{ fontSize: 56 }} /> : <StopIcon sx={{ fontSize: 56 }} />}
            </IconButton>
          </Box>
          <Typography sx={{ mt: 3 }} color="text.secondary">{voiceLabel}</Typography>
          {!Recognition && <Typography variant="caption" color="error">Voice needs Chrome or Edge (Web Speech API).</Typography>}
        </Box>
      )}

      {(mode === 'text' || showTranscript) && (
        <Box sx={{ flexGrow: 1, overflowY: 'auto', p: 2, bgcolor: '#f8f9fa', borderRadius: 2 }}>
          {messages.map((m, i) => <Bubble key={i} m={m} />)}
          {busy && mode === 'text' && <Typography variant="caption" color="text.secondary">{agent.name} is typing…</Typography>}
          <div ref={endRef} />
        </Box>
      )}

      {mode === 'text' && (
        <Box component="form" onSubmit={(e) => { e.preventDefault(); const t = input; setInput(''); send(t, 'text') }} sx={{ display: 'flex', gap: 1, mt: 1.5 }}>
          <TextField fullWidth size="small" placeholder={`Ask ${agent.name} about products, pricing, policies…`} value={input} onChange={(e) => setInput(e.target.value)} disabled={busy} />
          <IconButton type="submit" disabled={busy || !input.trim()} sx={{ color: '#fff', background: gradients.primary, '&:hover': { background: gradients.primary }, '&.Mui-disabled': { background: '#ddd' } }}><SendIcon /></IconButton>
        </Box>
      )}
    </Box>
  )
}
