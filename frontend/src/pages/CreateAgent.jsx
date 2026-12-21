import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Alert, Box, Button, Chip, IconButton, List, ListItem, ListItemText, Stack, Step, StepLabel, Stepper, Typography } from '@mui/material'
import DeleteIcon from '@mui/icons-material/Delete'
import AddIcon from '@mui/icons-material/Add'
import api, { errorMessage } from '../api.js'
import AgentForm, { EMPTY_AGENT } from '../components/AgentForm.jsx'
import { FileDrop, uploadFiles } from '../components/DocumentsPanel.jsx'
import { EMPTY_SCHEDULE, ScheduleForm } from '../components/SchedulesPanel.jsx'
import { HeaderCard, fmtBytes } from '../components/ui.jsx'

const STEPS = ['Company profile', 'Knowledge base (optional)', 'Outbound calls (optional)', 'Review & create']

export default function CreateAgent() {
  const navigate = useNavigate()
  const [step, setStep] = useState(0)
  const [agent, setAgent] = useState(EMPTY_AGENT)
  const [files, setFiles] = useState([])
  const [schedules, setSchedules] = useState([])
  const [draft, setDraft] = useState(EMPTY_SCHEDULE())
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  const next = () => {
    if (step === 0 && (!agent.name.trim() || !agent.company_name.trim())) return setError('Agent name and company name are required.')
    setError('')
    setStep(step + 1)
  }
  const addSchedule = () => {
    if (!draft.contact_name || !draft.phone) return setError('Customer name and phone are required.')
    if (!draft.consent) return setError('Customer consent is required for automated calls.')
    setError('')
    setSchedules([...schedules, draft])
    setDraft(EMPTY_SCHEDULE())
  }

  const create = async () => {
    setSaving(true)
    setError('')
    try {
      const { data } = await api.post('/api/agents', agent)
      const problems = []
      if (files.length) await uploadFiles(data.id, files).catch((e) => problems.push(errorMessage(e)))
      for (const s of schedules) await api.post(`/api/agents/${data.id}/schedules`, s).catch((e) => problems.push(`${s.contact_name}: ${errorMessage(e)}`))
      navigate(`/agents/${data.id}`, { state: { problems } })
    } catch (e) {
      setError(errorMessage(e))
      setSaving(false)
    }
  }

  return (
    <HeaderCard data-tour="create-agent" color="primary" title="Create AI sales agent" subtitle="Configure the agent, add company documents for RAG and set up calling schedules.">
      <Stepper activeStep={step} alternativeLabel sx={{ my: 3 }}>
        {STEPS.map((s) => <Step key={s}><StepLabel>{s}</StepLabel></Step>)}
      </Stepper>
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}

      {step === 0 && <AgentForm value={agent} onChange={setAgent} />}

      {step === 1 && (
        <Box>
          <FileDrop onFiles={(f) => setFiles([...files, ...f])} />
          <List dense>
            {files.map((f, i) => (
              <ListItem key={i} secondaryAction={<IconButton onClick={() => setFiles(files.filter((_, j) => j !== i))}><DeleteIcon /></IconButton>}>
                <ListItemText primary={f.name} secondary={fmtBytes(f.size)} />
              </ListItem>
            ))}
          </List>
          <Typography variant="caption" color="text.secondary">Documents are processed by the HPC queue (MPI/OpenMP) after the agent is created.</Typography>
        </Box>
      )}

      {step === 2 && (
        <Box>
          <ScheduleForm value={draft} onChange={setDraft} />
          <Button startIcon={<AddIcon />} onClick={addSchedule} sx={{ mt: 1 }}>Add call</Button>
          <Stack direction="row" sx={{ mt: 2, flexWrap: 'wrap', gap: 1 }}>
            {schedules.map((s, i) => <Chip key={i} label={`${s.contact_name} · ${s.scheduled_local.replace('T', ' ')} ${s.timezone}`} onDelete={() => setSchedules(schedules.filter((_, j) => j !== i))} />)}
          </Stack>
          <Typography variant="caption" color="text.secondary" display="block" sx={{ mt: 2 }}>Calls are only placed with recorded consent and within 9:00–21:00 in the customer&apos;s time zone.</Typography>
        </Box>
      )}

      {step === 3 && (
        <Box>
          <Typography><b>{agent.name}</b> for <b>{agent.company_name}</b> · tone {agent.tone} · {agent.language}</Typography>
          <Typography sx={{ mt: 1 }}>{files.length} document(s) to index · {schedules.length} call(s) to schedule</Typography>
        </Box>
      )}

      <Box sx={{ display: 'flex', justifyContent: 'space-between', mt: 4 }}>
        <Button disabled={step === 0 || saving} onClick={() => setStep(step - 1)}>Back</Button>
        {step < 3 ? <Button variant="contained" onClick={next}>Next</Button> : <Button variant="contained" onClick={create} disabled={saving}>{saving ? 'Creating…' : 'Create agent'}</Button>}
      </Box>
    </HeaderCard>
  )
}
