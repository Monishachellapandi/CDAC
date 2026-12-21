import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Alert, Box, Button, MenuItem, TextField } from '@mui/material'
import OpenInNewIcon from '@mui/icons-material/OpenInNew'
import api from '../api.js'
import ChatPanel from '../components/ChatPanel.jsx'
import { HeaderCard } from '../components/ui.jsx'

export default function Chat() {
  const { agentId } = useParams()
  const navigate = useNavigate()
  const [agents, setAgents] = useState(null)
  useEffect(() => { api.get('/api/agents').then((r) => setAgents(r.data)) }, [])

  if (agents && !agents.length) return <Alert severity="info">Create an agent first to start chatting.</Alert>
  const agent = agents?.find((a) => String(a.id) === agentId) || agents?.[0]

  return (
    <HeaderCard
      data-tour="chat"
      color="primary"
      title="Customer conversation"
      subtitle="Test your agent the way customers see it — type, or switch to voice for spoken answers."
      action={agent && <Button variant="outlined" size="small" sx={{ color: '#fff', borderColor: '#fff' }} startIcon={<OpenInNewIcon />} href={`/widget/${agent.id}`} target="_blank">Customer link</Button>}
    >
      {agents && (
        <Box sx={{ mt: 1 }}>
          <TextField select size="small" label="Agent" value={agent.id} onChange={(e) => navigate(`/chat/${e.target.value}`)} sx={{ minWidth: 260, mb: 2 }}>
            {agents.map((a) => <MenuItem key={a.id} value={a.id}>{a.name} — {a.company_name} ({a.vectors} vectors)</MenuItem>)}
          </TextField>
          <ChatPanel agent={agent} />
        </Box>
      )}
    </HeaderCard>
  )
}
