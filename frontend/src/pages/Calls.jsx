import { useCallback, useEffect, useState } from 'react'
import { Alert, Box } from '@mui/material'
import api, { errorMessage } from '../api.js'
import { ScheduleTable } from '../components/SchedulesPanel.jsx'
import { HeaderCard } from '../components/ui.jsx'

export default function Calls() {
  const [rows, setRows] = useState([])
  const [twilio, setTwilio] = useState(null)
  const [msg, setMsg] = useState(null)
  const load = useCallback(() => api.get('/api/calls').then((r) => setRows(r.data)), [])
  useEffect(() => {
    load()
    api.get('/api/dashboard').then((r) => setTwilio(r.data.integrations))
    const t = setInterval(load, 5000)
    return () => clearInterval(t)
  }, [load])

  const act = async (fn) => {
    setMsg(null)
    try {
      const r = await fn()
      if (r?.data?.status_detail) setMsg({ severity: r.data.status === 'failed' || r.data.status === 'blocked' ? 'error' : 'info', text: r.data.status_detail })
    } catch (e) {
      setMsg({ severity: 'error', text: errorMessage(e) })
    }
    load()
  }

  return (
    <HeaderCard data-tour="calls" color="info" title="Scheduled outbound calls" subtitle="Calls are placed through Twilio at the customer's local time, with consent and calling-hour checks.">
      {twilio && !twilio.twilio && <Alert severity="warning" sx={{ mb: 2 }}>Twilio is not configured. Set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM_NUMBER and PUBLIC_BASE_URL in backend/.env.</Alert>}
      {msg && <Alert severity={msg.severity} sx={{ mb: 2 }}>{msg.text}</Alert>}
      <Box sx={{ overflowX: 'auto' }}><ScheduleTable rows={rows} act={act} showAgent /></Box>
    </HeaderCard>
  )
}
