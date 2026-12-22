import { useCallback, useEffect, useRef, useState } from 'react'
import { Link as RouterLink, useLocation, useNavigate, useParams } from 'react-router-dom'
import { Alert, Box, Button, Snackbar, Stack, Tab, Tabs } from '@mui/material'
import api, { errorMessage } from '../api.js'
import AgentForm from '../components/AgentForm.jsx'
import DocumentsPanel from '../components/DocumentsPanel.jsx'
import SchedulesPanel from '../components/SchedulesPanel.jsx'
import { HeaderCard, TrainingStatusChip } from '../components/ui.jsx'

export default function AgentDetail() {
  const { agentId } = useParams()
  const navigate = useNavigate()
  const { state } = useLocation()
  const [agent, setAgent] = useState(null)
  const [tab, setTab] = useState(state ? 1 : 0)
  const [error, setError] = useState(state?.problems?.join(' · ') || '')
  const [saved, setSaved] = useState(false)

  const docsKey = useRef('')

  useEffect(() => { api.get(`/api/agents/${agentId}`).then((r) => setAgent(r.data)).catch((e) => setError(errorMessage(e))) }, [agentId])

  const refreshVectors = useCallback((docs) => {
    const key = docs.map((d) => `${d.id}:${d.status}`).join(',')
    if (key === docsKey.current) return
    docsKey.current = key
    api.get(`/api/agents/${agentId}`).then((r) => setAgent((a) => a ? { ...a, ...r.data } : a))
  }, [agentId])

  const save = async () => {
    try {
      const { data } = await api.put(`/api/agents/${agentId}`, agent)
      setAgent(data)
      setSaved(true)
    } catch (e) {
      setError(errorMessage(e))
    }
  }
  const remove = async () => {
    if (!window.confirm(`Delete agent ${agent.name} and all its documents?`)) return
    try {
      await api.delete(`/api/agents/${agentId}`)
      navigate('/agents')
    } catch (e) {
      setError(errorMessage(e))
    }
  }

  if (!agent) return error ? <Alert severity="error">{error}</Alert> : null
  return (
    <HeaderCard
      color="dark"
      title={`${agent.name} · ${agent.company_name}`}
      subtitle={`${agent.vectors} vectors in the knowledge base`}
      action={(
        <Stack direction="row" spacing={1} alignItems="center">
          <TrainingStatusChip status={agent.training_status} pendingDocuments={agent.pending_documents} />
          <Button variant="contained" component={RouterLink} to={`/chat/${agent.id}`}>Open chat</Button>
        </Stack>
      )}
    >
      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 3 }}>
        <Tab label="Profile" />
        <Tab label="Knowledge base" />
        <Tab label="Outbound calls" />
      </Tabs>
      {error && <Alert severity="warning" onClose={() => setError('')} sx={{ mb: 2 }}>{error}</Alert>}
      {tab === 0 && (
        <Box>
          <AgentForm value={agent} onChange={setAgent} />
          <Box sx={{ display: 'flex', justifyContent: 'space-between', mt: 3 }}>
            <Button color="error" onClick={remove}>Delete agent</Button>
            <Button variant="contained" onClick={save}>Save changes</Button>
          </Box>
        </Box>
      )}
      {tab === 1 && <DocumentsPanel agentId={agent.id} onChange={refreshVectors} />}
      {tab === 2 && <SchedulesPanel agentId={agent.id} />}
      <Snackbar open={saved} autoHideDuration={2500} onClose={() => setSaved(false)} message="Agent saved" />
    </HeaderCard>
  )
}
