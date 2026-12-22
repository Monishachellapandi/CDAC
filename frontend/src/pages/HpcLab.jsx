import { useCallback, useEffect, useState } from 'react'
import { Alert, Box, Button, Card, CardContent, Chip, Grid, LinearProgress, MenuItem, Stack, Step, StepLabel, Stepper, Table, TableBody, TableCell, TableHead, TableRow, TextField, Typography } from '@mui/material'
import PlayArrowIcon from '@mui/icons-material/PlayArrow'
import PersonIcon from '@mui/icons-material/Person'
import HubIcon from '@mui/icons-material/Hub'
import SpeedIcon from '@mui/icons-material/Speed'
import VerifiedIcon from '@mui/icons-material/Verified'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import api, { errorMessage } from '../api.js'
import { HeaderCard, StatCard, StatusChip, fmtBytes, fmtDate, fmtSec } from '../components/ui.jsx'

const STAGES = [['model_load_s', 'Model load'], ['extract_s', 'Extract (PyMuPDF)'], ['clean_s', 'Clean (OpenMP)'], ['chunk_s', 'Chunk'], ['embed_s', 'Embed (learn)']]
const PIPELINE = [
  ['Extract', 'PyMuPDF reads the text of every page.'],
  ['Clean', 'A C kernel parallelised with OpenMP threads removes noise and whitespace.'],
  ['Chunk', 'Text is split into ~800-character passages with overlap.'],
  ['Embed', 'The Sentence-Transformer encodes each passage as a 384-number vector so it can be retrieved. This prepares knowledge; it does not fine-tune the language model.'],
  ['Index', 'Vectors are stored in FAISS; chats and calls search them for every question.'],
]
const RUN_STEPS = ['Queued', 'Normal run (1 process)', 'HPC run (MPI + OpenMP)', 'Compared']
const stepOf = (s) => ({ queued: 0, serial: 1, hpc: 2, completed: 4, failed: 4 })[s] ?? 0
const n = (v, d = 2) => (v == null ? '—' : v.toFixed(d))

function HowItWorks() {
  return (
    <HeaderCard color="dark" title="How HPC prepares the knowledge base" subtitle="Documents are indexed for retrieval, not used to fine-tune the language model. The same pipeline runs in both modes; only the way work is split changes." data-tour="lab-how">
      <Grid container spacing={2}>
        {PIPELINE.map(([t, d], i) => (
          <Grid key={t} size={{ xs: 12, sm: 6, md: 2.4 }}>
            <Box sx={{ p: 1.5, height: '100%', borderRadius: 2, bgcolor: '#f8f9fa', border: '1px solid #e9ecef' }}>
              <Typography variant="subtitle2">{i + 1}. {t}</Typography>
              <Typography variant="body2" color="text.secondary">{d}</Typography>
            </Box>
          </Grid>
        ))}
        <Grid size={{ xs: 12, md: 6 }}>
          <Alert icon={<PersonIcon />} severity="info"><b>Normal:</b> one process with one thread reads page 1, 2, 3 … to the end, one after another. Time grows with every page.</Alert>
        </Grid>
        <Grid size={{ xs: 12, md: 6 }}>
          <Alert icon={<HubIcon />} severity="success"><b>HPC:</b> <code>mpirun</code> starts N processes (MPI ranks). Each rank takes a block of pages and uses its own OpenMP/torch threads; rank 0 gathers the vectors. On a cluster the ranks run on different nodes through Slurm.</Alert>
        </Grid>
      </Grid>
    </HeaderCard>
  )
}

function Results({ run }) {
  const s = run.serial
  const h = run.hpc
  const c = run.comparison
  const stages = STAGES.map(([k, l]) => ({ stage: l, Normal: +(s[k] || 0).toFixed(3), HPC: +(h[k] || 0).toFixed(3) }))
  const ranks = (h.per_rank || []).map((r) => ({ rank: `Rank ${r.rank} · p${r.pages[0] + 1}–${r.pages[1]}`, 'Model load': +r.model_load_s.toFixed(2), Embed: +(r.embed_s || 0).toFixed(2), 'Extract + clean + chunk': +((r.extract_s || 0) + (r.clean_s || 0) + (r.chunk_s || 0)).toFixed(2), chunks: r.chunks }))
  return (
    <Box data-tour="lab-results">
      <Grid container spacing={3} rowSpacing={6} sx={{ mt: 4 }}>
        <Grid size={{ xs: 12, sm: 6, lg: 3 }}><StatCard color="dark" icon={<PersonIcon />} title="Normal processing" value={fmtSec(s.processing_s)} footer={`1 process × 1 thread · wall ${fmtSec(s.wall_s)}`} /></Grid>
        <Grid size={{ xs: 12, sm: 6, lg: 3 }}><StatCard color="info" icon={<HubIcon />} title="HPC processing" value={fmtSec(h.processing_s)} footer={`${run.ranks} ranks × ${run.threads} threads · wall ${fmtSec(h.wall_s)}`} /></Grid>
        <Grid size={{ xs: 12, sm: 6, lg: 3 }}><StatCard color="success" icon={<SpeedIcon />} title="Speed-up" value={`${n(c.speedup)}×`} footer={`efficiency ${n(c.efficiency * 100, 0)}% of ${c.cores} cores · wall ${n(c.wall_speedup)}×`} /></Grid>
        <Grid size={{ xs: 12, sm: 6, lg: 3 }}><StatCard color="primary" icon={<VerifiedIcon />} title="Same knowledge" value={`${c.matching_chunks ?? '—'}/${h.chunks}`} footer={`identical chunks · max vector diff ${c.max_vector_diff == null ? '—' : c.max_vector_diff.toExponential(1)}`} /></Grid>
      </Grid>
      <Grid container spacing={3} sx={{ mt: 1 }}>
        <Grid size={{ xs: 12, lg: 6 }}>
          <Card><CardContent>
            <Typography variant="h6">Time per pipeline step (seconds)</Typography>
            <Typography variant="body2" color="text.secondary" gutterBottom>For HPC each step shows the slowest rank, because all ranks must finish.</Typography>
            <Box sx={{ height: 280 }}>
              <ResponsiveContainer><BarChart data={stages}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="stage" tick={{ fontSize: 11 }} /><YAxis width={40} /><Tooltip /><Legend /><Bar isAnimationActive={false} dataKey="Normal" fill="#42424a" radius={[4, 4, 0, 0]} /><Bar isAnimationActive={false} dataKey="HPC" fill="#1A73E8" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer>
            </Box>
          </CardContent></Card>
        </Grid>
        <Grid size={{ xs: 12, lg: 6 }}>
          <Card><CardContent>
            <Typography variant="h6">Work done by each MPI rank (seconds)</Typography>
            <Typography variant="body2" color="text.secondary" gutterBottom>Pages are split evenly; ranks with denser pages produce more chunks and take longer.</Typography>
            <Box sx={{ height: 280 }}>
              <ResponsiveContainer><BarChart data={ranks} layout="vertical"><CartesianGrid strokeDasharray="3 3" horizontal={false} /><XAxis type="number" /><YAxis type="category" dataKey="rank" width={130} tick={{ fontSize: 11 }} /><Tooltip /><Legend /><Bar isAnimationActive={false} stackId="a" dataKey="Model load" fill="#bdbdbd" /><Bar isAnimationActive={false} stackId="a" dataKey="Extract + clean + chunk" fill="#fb8c00" /><Bar isAnimationActive={false} stackId="a" dataKey="Embed" fill="#1A73E8" /></BarChart></ResponsiveContainer>
            </Box>
          </CardContent></Card>
        </Grid>
      </Grid>
      <Alert severity="info" sx={{ mt: 3 }}>
        <b>How to read this:</b> processing time is extract + clean + chunk + embed. HPC cut it from {fmtSec(s.processing_s)} to {fmtSec(h.processing_s)}.
        Wall time also includes starting the MPI processes and loading the model once per rank ({fmtSec(h.model_load_s)}), a fixed cost that larger documents pay off.
        {c.boundary_chunks > 0 && ` ${c.boundary_chunks} chunk(s) differ only because a passage crossing the page boundary between two ranks is split there.`}
      </Alert>
    </Box>
  )
}

export default function HpcLab() {
  const [info, setInfo] = useState(null)
  const [hostUsage, setHostUsage] = useState(null)
  const [agents, setAgents] = useState([])
  const [agentId, setAgentId] = useState('')
  const [docs, setDocs] = useState([])
  const [docId, setDocId] = useState('')
  const [ranks, setRanks] = useState(2)
  const [threads, setThreads] = useState(1)
  const [runs, setRuns] = useState([])
  const [selected, setSelected] = useState(null)
  const [error, setError] = useState('')

  const loadRuns = useCallback(() => api.get('/api/lab/runs').then((r) => setRuns(r.data)), [])
  useEffect(() => {
    api.get('/api/lab').then((r) => setInfo(r.data))
    api.get('/api/agents').then((r) => { setAgents(r.data); if (r.data[0]) setAgentId(r.data[0].id) })
    loadRuns()
  }, [loadRuns])
  useEffect(() => {
    let active = true
    const loadUsage = () => api.get('/api/scheduler').then((r) => {
      if (active) setHostUsage(r.data.host_usage)
    })
    loadUsage()
    const timer = setInterval(loadUsage, 2000)
    return () => {
      active = false
      clearInterval(timer)
    }
  }, [])
  useEffect(() => {
    if (!agentId) return
    api.get(`/api/agents/${agentId}/documents`).then((r) => {
      const ready = r.data.filter((d) => d.status === 'ready')
      setDocs(ready)
      setDocId(ready[0]?.id ?? '')
    })
  }, [agentId])
  const active = runs.find((r) => !['completed', 'failed'].includes(r.status))
  useEffect(() => {
    if (!active) return
    const t = setInterval(() => { loadRuns(); api.get('/api/lab').then((r) => setInfo(r.data)) }, 1500)
    return () => clearInterval(t)
  }, [active, loadRuns])

  const run = selected ? runs.find((r) => r.id === selected) : runs[0]
  const start = async () => {
    setError('')
    try {
      const r = await api.post('/api/lab/runs', { document_id: docId, ranks, threads })
      setSelected(r.data.id)
      loadRuns()
    } catch (e) {
      setError(errorMessage(e))
    }
  }
  const cores = info?.total_cores || 2

  return (
    <Box>
      <HowItWorks />
      <HeaderCard color="info" title="Run a comparison" subtitle="Pick a real uploaded document. It is processed twice: normally, then with HPC." data-tour="lab-run">
        {info && (
          <Box sx={{ mb: 2 }}>
            <Stack direction="row" sx={{ flexWrap: 'wrap', gap: 1 }}>
              <Chip size="small" label={`${info.total_cores} CPU cores`} />
              {hostUsage && <Chip size="small" label={`Host CPU ${hostUsage.cpu_percent}%`} />}
              {hostUsage && <Chip size="small" label={`Host RAM ${hostUsage.memory_percent}%`} />}
              {hostUsage && <Chip size="small" label={`Backend RAM ${hostUsage.backend_memory_mb} MB`} />}
              <Chip size="small" color={info.mpi_available ? 'success' : 'error'} label={`MPI ${info.mpi_available ? 'ready' : 'missing'}`} />
              <Chip size="small" color={info.openmp_kernel ? 'success' : 'default'} label={`OpenMP kernel ${info.openmp_kernel ? 'on' : 'off'}`} />
              <Chip size="small" label={`model ${info.embedding_model}`} />
              <Chip size="small" label={`chunks ${info.chunk_size} chars, overlap ${info.chunk_overlap}`} />
            </Stack>
            {hostUsage && <Typography variant="caption" color="text.secondary">CPU/RAM are host-wide measurements; Backend RAM is the API process, not individual MPI workers.</Typography>}
          </Box>
        )}
        {info && (!info.mpi_available || !info.openmp_kernel || info.embedding_model === 'hashing-fallback') && (
          <Alert severity="warning" sx={{ mb: 2 }}>
            This machine is not currently demonstrating the full HPC pipeline:
            {!info.mpi_available && ' MPI is unavailable, so distributed processing cannot run.'}
            {!info.openmp_kernel && ' The OpenMP cleaning kernel is unavailable.'}
            {info.embedding_model === 'hashing-fallback' && ' Sentence-Transformers is unavailable, so fast hashing embeddings are being used instead.'}
            {' '}Uploads on this setup may finish quickly because they are not using distributed MPI processing or the full embedding model.
          </Alert>
        )}
        <Grid container spacing={2} sx={{ alignItems: 'center' }}>
          <Grid size={{ xs: 12, md: 3 }}><TextField select fullWidth size="small" label="Agent" value={agentId} onChange={(e) => setAgentId(e.target.value)}>{agents.map((a) => <MenuItem key={a.id} value={a.id}>{a.name}</MenuItem>)}</TextField></Grid>
          <Grid size={{ xs: 12, md: 4 }}><TextField select fullWidth size="small" label="Document (ready)" value={docId} onChange={(e) => setDocId(e.target.value)} helperText={docs.length ? '' : 'Upload a document to this agent first'}>{docs.map((d) => <MenuItem key={d.id} value={d.id}>{d.filename} · {d.pages} pages · {fmtBytes(d.size_bytes)}</MenuItem>)}</TextField></Grid>
          <Grid size={{ xs: 6, md: 2 }}><TextField select fullWidth size="small" label="MPI ranks" value={ranks} onChange={(e) => setRanks(e.target.value)}>{Array.from({ length: Math.max(cores, 4) }, (_, i) => i + 1).map((v) => <MenuItem key={v} value={v}>{v}{v > cores ? ' (oversubscribed)' : ''}</MenuItem>)}</TextField></Grid>
          <Grid size={{ xs: 6, md: 1 }}><TextField select fullWidth size="small" label="Threads" value={threads} onChange={(e) => setThreads(e.target.value)}>{[1, 2, 4].map((v) => <MenuItem key={v} value={v}>{v}</MenuItem>)}</TextField></Grid>
          <Grid size={{ xs: 12, md: 2 }}><Button fullWidth variant="contained" startIcon={<PlayArrowIcon />} disabled={!docId || !!active || !info?.mpi_available} onClick={start}>Run</Button></Grid>
        </Grid>
        {ranks * threads > cores && <Alert severity="warning" sx={{ mt: 2 }}>{ranks * threads} workers on {cores} cores: they will share CPUs, so expect lower efficiency.</Alert>}
        {error && <Alert severity="error" sx={{ mt: 2 }}>{error}</Alert>}
        {run && (
          <Box sx={{ mt: 3 }}>
            <Typography variant="subtitle2">Run #{run.id}: {run.filename} ({run.pages} pages)</Typography>
            <Stepper activeStep={stepOf(run.status)} alternativeLabel sx={{ mt: 2 }}>
              {RUN_STEPS.map((l) => <Step key={l}><StepLabel error={run.status === 'failed' && l === 'Compared'}>{l}</StepLabel></Step>)}
            </Stepper>
            {active?.id === run.id && <LinearProgress sx={{ mt: 2 }} />}
            {run.error && <Alert severity="error" sx={{ mt: 2 }}>{run.error}</Alert>}
          </Box>
        )}
      </HeaderCard>

      {run?.status === 'completed' && <Results run={run} />}

      {info && (
        <HeaderCard color="success" title="What the runtime model has learned" subtitle="A scikit-learn RandomForest trained only on measured runs (queue jobs and Lab runs); it predicts how long new uploads will take.">
          <Stack direction="row" sx={{ flexWrap: 'wrap', gap: 1 }}>
            <Chip label={`mode: ${info.predictor.mode}`} color={info.predictor.mode === 'random-forest' ? 'success' : 'warning'} />
            <Chip label={`${info.predictor.observed_jobs} real runs learned`} />
            <Chip label={`features: ${info.predictor.features.join(', ')}`} />
            <Chip label={`MAE ${info.predictor.mae_s ?? '—'} s`} />
          </Stack>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
            The forest is trained once {info.predictor.min_samples} runs exist; before that it uses the measured seconds-per-page rate. Every Lab run adds two real samples (normal and HPC).
          </Typography>
        </HeaderCard>
      )}

      {runs.length > 0 && (
        <HeaderCard color="dark" title="Experiment history" subtitle="Click a row to show its results.">
          <Table size="small">
            <TableHead><TableRow><TableCell>#</TableCell><TableCell>Document</TableCell><TableCell>Config</TableCell><TableCell>Normal</TableCell><TableCell>HPC</TableCell><TableCell>Speed-up</TableCell><TableCell>Status</TableCell><TableCell>Started</TableCell></TableRow></TableHead>
            <TableBody>
              {runs.map((r) => (
                <TableRow key={r.id} hover selected={run?.id === r.id} onClick={() => setSelected(r.id)} sx={{ cursor: 'pointer' }}>
                  <TableCell>{r.id}</TableCell>
                  <TableCell>{r.filename}<br /><small>{r.pages} pages</small></TableCell>
                  <TableCell>{r.ranks} ranks × {r.threads} thr</TableCell>
                  <TableCell>{fmtSec(r.serial.processing_s)}</TableCell>
                  <TableCell>{fmtSec(r.hpc.processing_s)}</TableCell>
                  <TableCell>{r.comparison.speedup ? `${n(r.comparison.speedup)}×` : '—'}</TableCell>
                  <TableCell><StatusChip status={r.status === 'serial' || r.status === 'hpc' ? 'running' : r.status} /></TableCell>
                  <TableCell>{fmtDate(r.created_at)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </HeaderCard>
      )}
    </Box>
  )
}
