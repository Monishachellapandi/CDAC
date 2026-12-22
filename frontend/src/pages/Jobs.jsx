import { Fragment, useEffect, useState } from 'react'
import { Box, Button, Chip, Collapse, Grid, IconButton, LinearProgress, Table, TableBody, TableCell, TableHead, TableRow, Typography } from '@mui/material'
import KeyboardArrowDownIcon from '@mui/icons-material/KeyboardArrowDown'
import KeyboardArrowUpIcon from '@mui/icons-material/KeyboardArrowUp'
import DeveloperBoardIcon from '@mui/icons-material/DeveloperBoard'
import HourglassTopIcon from '@mui/icons-material/HourglassTop'
import PsychologyIcon from '@mui/icons-material/Psychology'
import AccountTreeIcon from '@mui/icons-material/AccountTree'
import MemoryIcon from '@mui/icons-material/Memory'
import api from '../api.js'
import { HeaderCard, StatCard, StatusChip, fmtBytes, fmtDate, fmtSec } from '../components/ui.jsx'

const STAGES = [['model_load_s', 'Model load'], ['extract_s', 'Extraction'], ['clean_s', 'OpenMP clean'], ['chunk_s', 'Chunking'], ['embed_s', 'Embedding']]
const PRIORITY = ['low', 'normal', 'high']

function JobRow({ j }) {
  const [open, setOpen] = useState(false)
  const t = j.stage_timings || {}
  return (
    <Fragment>
      <TableRow hover>
        <TableCell padding="checkbox"><IconButton size="small" onClick={() => setOpen(!open)}>{open ? <KeyboardArrowUpIcon /> : <KeyboardArrowDownIcon />}</IconButton></TableCell>
        <TableCell>#{j.id}</TableCell>
        <TableCell><b>{j.filename}</b><br /><small>{j.agent_name} · {j.pages} pages · {fmtBytes(j.size_bytes)}</small></TableCell>
        <TableCell><Chip size="small" variant="outlined" label={PRIORITY[j.priority]} /></TableCell>
        <TableCell><Chip size="small" color={j.backend === 'local' ? 'default' : 'info'} label={j.backend} /><br /><small>{j.ranks} rank × {j.threads} thr</small></TableCell>
        <TableCell>{fmtSec(j.predicted_wait_s)} / {fmtSec(j.actual_wait_s)}</TableCell>
        <TableCell>{fmtSec(j.predicted_runtime_s)} / {fmtSec(j.actual_runtime_s)}</TableCell>
        <TableCell><StatusChip status={j.status} />{j.status === 'running' && <LinearProgress sx={{ mt: 0.5 }} />}</TableCell>
      </TableRow>
      <TableRow>
        <TableCell colSpan={8} sx={{ py: 0, borderBottom: open ? undefined : 'none' }}>
          <Collapse in={open} unmountOnExit>
            <Box sx={{ py: 2 }}>
              <Typography variant="body2" sx={{ mb: 1 }}>Submitted {fmtDate(j.submitted_at)} · started {fmtDate(j.started_at)} · finished {fmtDate(j.finished_at)} · queue length at submit {j.queue_length_at_submit}</Typography>
              <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
                {STAGES.map(([k, l]) => t[k] != null && <Chip key={k} size="small" label={`${l}: ${fmtSec(t[k])}`} />)}
                {t.wall_s != null && <Chip size="small" color="info" label={`MPI wall: ${fmtSec(t.wall_s)}`} />}
              </Box>
              {t.per_rank && (
                <Table size="small" sx={{ mt: 1, maxWidth: 640 }}>
                  <TableHead><TableRow><TableCell>Rank</TableCell><TableCell>Pages</TableCell><TableCell>Chunks</TableCell><TableCell>Extract</TableCell><TableCell>Embed</TableCell></TableRow></TableHead>
                  <TableBody>{t.per_rank.map((r) => <TableRow key={r.rank}><TableCell>{r.rank}</TableCell><TableCell>{r.pages[0] + 1}–{r.pages[1]}</TableCell><TableCell>{r.chunks}</TableCell><TableCell>{fmtSec(r.extract_s)}</TableCell><TableCell>{fmtSec(r.embed_s)}</TableCell></TableRow>)}</TableBody>
                </Table>
              )}
              {j.status === 'failed' && <Button size="small" variant="outlined" sx={{ mt: 1 }} onClick={() => api.post(`/api/jobs/${j.id}/retry`)}>Retry job</Button>}
              {j.error && <Typography variant="body2" color="error" sx={{ mt: 1, whiteSpace: 'pre-wrap', fontFamily: 'monospace', fontSize: 12 }}>{j.error}</Typography>}
            </Box>
          </Collapse>
        </TableCell>
      </TableRow>
    </Fragment>
  )
}

export default function Jobs() {
  const [jobs, setJobs] = useState([])
  const [s, setS] = useState(null)
  useEffect(() => {
    const load = () => {
      api.get('/api/jobs').then((r) => setJobs(r.data))
      api.get('/api/scheduler').then((r) => setS(r.data))
    }
    load()
    const t = setInterval(load, 2000)
    return () => clearInterval(t)
  }, [])

  return (
    <Box sx={{ pt: 3 }}>
      {s && (
        <Grid container spacing={3} rowSpacing={6} data-tour="jobs-stats">
          <Grid size={{ xs: 12, sm: 6, lg: 3 }}><StatCard color="info" icon={<DeveloperBoardIcon />} title="Cores allocated" value={`${s.busy_cores}/${s.total_cores}`} footer={`max ${s.max_concurrent_jobs} concurrent jobs`} /></Grid>
          <Grid size={{ xs: 12, sm: 6, lg: 3 }}><StatCard color="warning" icon={<HourglassTopIcon />} title="Queue" value={`${s.running} · ${s.queued}`} footer="running · waiting" /></Grid>
          <Grid size={{ xs: 12, sm: 6, lg: 3 }}><StatCard color="success" icon={<PsychologyIcon />} title="Predictor MAE" value={s.predictor.mae_s != null ? `${s.predictor.mae_s}s` : '—'} footer={`${s.predictor.model} · ${s.predictor.observed_jobs} jobs learned`} /></Grid>
          <Grid size={{ xs: 12, sm: 6, lg: 3 }}><StatCard color="dark" icon={<AccountTreeIcon />} title="Backends" value={s.available_backends.length} footer={`${s.available_backends.join(', ')} · mode ${s.execution_backend}`} /></Grid>
          <Grid size={{ xs: 12, sm: 6, lg: 3 }}><StatCard color="primary" icon={<MemoryIcon />} title="Host utilization" value={`${s.host_usage.cpu_percent}% CPU`} footer={`${s.host_usage.memory_percent}% RAM · backend ${s.host_usage.backend_memory_mb} MB`} /></Grid>
        </Grid>
      )}
      {s && <Typography variant="caption" color="text.secondary">Host CPU/RAM are measured system-wide; allocated cores are scheduler reservations, not CPU utilization.</Typography>}
      <HeaderCard data-tour="jobs-table" color="success" title="Queue-aware knowledge preparation jobs" subtitle={s?.policy}>
        <Box sx={{ overflowX: 'auto' }}>
          <Table size="small">
            <TableHead>
              <TableRow><TableCell /><TableCell>Job</TableCell><TableCell>Document</TableCell><TableCell>Priority</TableCell><TableCell>Allocation</TableCell><TableCell>Wait (pred / actual)</TableCell><TableCell>Runtime (pred / actual)</TableCell><TableCell>Status</TableCell></TableRow>
            </TableHead>
            <TableBody>
              {jobs.map((j) => <JobRow key={j.id} j={j} />)}
              {!jobs.length && <TableRow><TableCell colSpan={8} align="center" sx={{ color: 'text.secondary' }}>No jobs yet. Upload documents to an agent to start one.</TableCell></TableRow>}
            </TableBody>
          </Table>
        </Box>
      </HeaderCard>
    </Box>
  )
}
