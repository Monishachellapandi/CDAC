import { useEffect, useState } from 'react'
import { Box, Card, CardContent, Chip, Grid, LinearProgress, Stack, Typography } from '@mui/material'
import SmartToyIcon from '@mui/icons-material/SmartToy'
import DescriptionIcon from '@mui/icons-material/Description'
import MemoryIcon from '@mui/icons-material/Memory'
import ForumIcon from '@mui/icons-material/Forum'
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import api from '../api.js'
import { ChartCard, StatCard, fmtSec } from '../components/ui.jsx'

const axis = { stroke: 'rgba(255,255,255,.8)', tick: { fill: '#fff', fontSize: 11 } }
const grid = <CartesianGrid stroke="rgba(255,255,255,.2)" strokeDasharray="5 5" vertical={false} />
const PIE = ['#fff', '#ffcdd2', '#bbdefb', '#c8e6c9']

export default function Dashboard() {
  const [d, setD] = useState(null)
  const [sched, setSched] = useState(null)
  useEffect(() => {
    const load = () => {
      api.get('/api/dashboard').then((r) => setD(r.data))
      api.get('/api/scheduler').then((r) => setSched(r.data))
    }
    load()
    const t = setInterval(load, 4000)
    return () => clearInterval(t)
  }, [])
  if (!d) return <LinearProgress />
  const c = d.counts

  return (
    <Box sx={{ pt: 3 }}>
      <Grid container spacing={3} rowSpacing={6}>
        <Grid size={{ xs: 12, sm: 6, lg: 3 }} data-tour="dash-stats"><StatCard color="dark" icon={<SmartToyIcon />} title="AI Agents" value={c.agents} footer={`${c.calls_scheduled} outbound calls scheduled`} /></Grid>
        <Grid size={{ xs: 12, sm: 6, lg: 3 }}><StatCard color="info" icon={<DescriptionIcon />} title="Knowledge docs" value={`${c.ready_documents}/${c.documents}`} footer="documents indexed in FAISS" /></Grid>
        <Grid size={{ xs: 12, sm: 6, lg: 3 }}><StatCard color="success" icon={<MemoryIcon />} title="HPC jobs" value={c.jobs_completed} footer={`${c.jobs_running} running · ${c.jobs_queued} queued · ${c.jobs_failed} failed`} /></Grid>
        <Grid size={{ xs: 12, sm: 6, lg: 3 }}><StatCard color="primary" icon={<ForumIcon />} title="Conversations" value={c.conversations} footer={`${c.calls_completed} phone calls completed`} /></Grid>

        <Grid size={{ xs: 12, lg: 4 }}>
          <ChartCard color="info" title="Customer messages" subtitle="Last 7 days, all channels" chart={
            <ResponsiveContainer><LineChart data={d.messages_per_day}>{grid}<XAxis dataKey="day" {...axis} /><YAxis allowDecimals={false} {...axis} width={28} /><Tooltip /><Line type="monotone" dataKey="messages" stroke="#fff" strokeWidth={3} dot={{ fill: '#fff' }} /></LineChart></ResponsiveContainer>
          } />
        </Grid>
        <Grid size={{ xs: 12, lg: 4 }} data-tour="dash-predictor">
          <ChartCard color="success" title="Predicted vs actual runtime" subtitle="scikit-learn workload model (seconds)" chart={
            <ResponsiveContainer><BarChart data={d.prediction_accuracy}>{grid}<XAxis dataKey="job" {...axis} /><YAxis {...axis} width={28} /><Tooltip /><Legend wrapperStyle={{ color: '#fff', fontSize: 11 }} /><Bar isAnimationActive={false} dataKey="predicted" fill="rgba(255,255,255,.5)" radius={[4, 4, 0, 0]} /><Bar isAnimationActive={false} dataKey="actual" fill="#fff" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer>
          } />
        </Grid>
        <Grid size={{ xs: 12, lg: 4 }}>
          <ChartCard color="dark" title="Execution backends" subtitle="Jobs per backend (local / MPI / Slurm)" chart={
            <ResponsiveContainer><PieChart><Pie isAnimationActive={false} data={d.backend_usage} dataKey="jobs" nameKey="backend" innerRadius={35} outerRadius={58} label={({ backend, jobs }) => `${backend}: ${jobs}`}>{d.backend_usage.map((_, i) => <Cell key={i} fill={PIE[i % PIE.length]} />)}</Pie><Tooltip /></PieChart></ResponsiveContainer>
          } />
        </Grid>

        <Grid size={{ xs: 12, md: 6 }} data-tour="dash-hpc">
          <Card><CardContent>
            <Typography variant="h6" gutterBottom>HPC resources</Typography>
            {sched && (
              <>
                <Typography variant="body2" color="text.secondary">Cores in use: {sched.busy_cores} / {sched.total_cores}</Typography>
                <LinearProgress variant="determinate" value={(100 * sched.busy_cores) / sched.total_cores} sx={{ height: 8, borderRadius: 4, my: 1 }} />
                <Stack direction="row" spacing={1} sx={{ flexWrap: 'wrap', gap: 1 }}>
                  {sched.available_backends.map((b) => <Chip key={b} size="small" color="info" label={b} />)}
                  <Chip size="small" color={sched.openmp_kernel ? 'success' : 'default'} label={`OpenMP kernel ${sched.openmp_kernel ? 'on' : 'off'}`} />
                  <Chip size="small" label={`avg runtime ${fmtSec(d.avg_runtime_s)}`} />
                  <Chip size="small" label={`avg wait ${fmtSec(d.avg_wait_s)}`} />
                  <Chip size="small" label={`model MAE ${sched.predictor.mae_s ?? '—'}s`} />
                </Stack>
              </>
            )}
          </CardContent></Card>
        </Grid>
        <Grid size={{ xs: 12, md: 6 }}>
          <Card><CardContent>
            <Typography variant="h6" gutterBottom>Integrations</Typography>
            <Stack spacing={1}>
              <Typography variant="body2"><b>LLM:</b> {d.integrations.llm}</Typography>
              <Typography variant="body2"><b>Embeddings:</b> {d.integrations.embeddings}</Typography>
              <Typography variant="body2"><b>Voice (browser):</b> Web Speech API — STT + TTS</Typography>
              <Typography variant="body2"><b>Twilio calls:</b> {d.integrations.twilio ? <Chip size="small" color="success" label="configured" /> : <Chip size="small" color="warning" label="not configured" />} {d.integrations.public_base_url && <small>· {d.integrations.public_base_url}</small>}</Typography>
            </Stack>
          </CardContent></Card>
        </Grid>
      </Grid>
    </Box>
  )
}
