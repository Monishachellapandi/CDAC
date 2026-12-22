import { useCallback, useEffect, useState } from 'react'
import { Link as RouterLink } from 'react-router-dom'
import { Alert, Box, Button, Card, CardActions, CardContent, Chip, Grid, Stack, Typography } from '@mui/material'
import SmartToyIcon from '@mui/icons-material/SmartToy'
import AddIcon from '@mui/icons-material/Add'
import api from '../api.js'
import { IconBox, TrainingStatusChip } from '../components/ui.jsx'

const PRIORITY = ['Low', 'Normal', 'High']

export default function Agents() {
  const [agents, setAgents] = useState(null)
  const load = useCallback(() => api.get('/api/agents').then((r) => setAgents(r.data)), [])
  useEffect(() => { load() }, [load])
  useEffect(() => {
    if (!agents?.some((agent) => agent.training_status === 'training')) return undefined
    const timer = setInterval(load, 2000)
    return () => clearInterval(timer)
  }, [agents, load])

  return (
    <Box data-tour="agents">
      <Box sx={{ display: 'flex', justifyContent: 'flex-end', mb: 5 }}>
        <Button variant="contained" startIcon={<AddIcon />} component={RouterLink} to="/agents/new">Create agent</Button>
      </Box>
      {agents && !agents.length && <Alert severity="info">No agents yet. Create your first AI sales agent.</Alert>}
      <Grid container spacing={3} rowSpacing={6}>
        {agents?.map((a, i) => (
          <Grid key={a.id} size={{ xs: 12, md: 6, xl: 4 }}>
            <Card>
              <CardContent>
                <Box sx={{ display: 'flex', gap: 2, mt: -4.5 }}>
                  <IconBox color={['primary', 'info', 'success', 'warning', 'dark'][i % 5]}><SmartToyIcon /></IconBox>
                  <Box sx={{ pt: 4 }}>
                    <Typography variant="h6">{a.name}</Typography>
                    <Typography variant="body2" color="text.secondary">{a.company_name}</Typography>
                  </Box>
                </Box>
                <Typography variant="body2" color="text.secondary" sx={{ mt: 2, minHeight: 40 }}>{a.description || 'No description'}</Typography>
                <Stack direction="row" sx={{ mt: 2, flexWrap: 'wrap', gap: 1 }}>
                  <TrainingStatusChip status={a.training_status} pendingDocuments={a.pending_documents} />
                  <Chip size="small" label={`${a.ready_documents}/${a.document_count} docs ready`} color={a.ready_documents ? 'success' : 'default'} />
                  <Chip size="small" label={`${a.vectors} vectors`} />
                  <Chip size="small" label={`${a.schedule_count} calls`} />
                  <Chip size="small" label={`${PRIORITY[a.priority]} priority`} variant="outlined" />
                  <Chip size="small" label={a.language} variant="outlined" />
                </Stack>
              </CardContent>
              <CardActions sx={{ px: 2, pb: 2 }}>
                <Button size="small" variant="contained" component={RouterLink} to={`/chat/${a.id}`}>Chat</Button>
                <Button size="small" component={RouterLink} to={`/agents/${a.id}`}>Manage</Button>
              </CardActions>
            </Card>
          </Grid>
        ))}
      </Grid>
    </Box>
  )
}
