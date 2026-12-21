import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { Alert, Box, Card, CardContent, Typography } from '@mui/material'
import api from '../api.js'
import ChatPanel from '../components/ChatPanel.jsx'
import { gradients } from '../theme.js'

export default function Widget() {
  const { agentId } = useParams()
  const [agent, setAgent] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => { api.get(`/api/agents/${agentId}`).then((r) => setAgent(r.data)).catch(() => setError('Agent not found')) }, [agentId])

  return (
    <Box sx={{ minHeight: '100vh', background: gradients.dark, display: 'grid', placeItems: 'center', p: 2 }}>
      <Card sx={{ width: '100%', maxWidth: 720 }}>
        <Box sx={{ mx: 2, mt: -3, p: 2, borderRadius: 2, background: gradients.primary, color: '#fff' }}>
          <Typography variant="h6" color="inherit">{agent ? `${agent.company_name} · ${agent.name}` : 'Sales assistant'}</Typography>
          <Typography variant="body2" sx={{ opacity: 0.85 }}>AI sales assistant · available 24/7</Typography>
        </Box>
        <CardContent>
          {error && <Alert severity="error">{error}</Alert>}
          {agent && <ChatPanel agent={agent} height="70vh" />}
        </CardContent>
      </Card>
    </Box>
  )
}
