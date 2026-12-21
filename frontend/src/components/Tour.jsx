import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { Box, Button, Paper, Popper, Typography } from '@mui/material'

export const TOUR = [
  { path: '/', target: 'nav', title: 'Welcome to the HPC AI Sales Agent', body: 'This tour walks through every screen: how an agent is built, how documents become knowledge with HPC, and how chats and calls use it. Use Next / Back, or Skip at any time.' },
  { path: '/', target: 'dash-stats', title: 'Dashboard: the big picture', body: 'Counts of agents, indexed documents, HPC jobs and conversations. Every number updates live as you work.' },
  { path: '/', target: 'dash-predictor', title: 'Predicted vs actual runtime', body: 'Before a document is processed, a scikit-learn RandomForest predicts how long it will take. After the job runs, the real time is measured and the model retrains on it, so predictions improve with every real job.' },
  { path: '/', target: 'dash-hpc', title: 'HPC resources', body: 'Shows how many CPU cores are busy, which backends exist (local, MPI, Slurm) and whether the OpenMP C kernel is active.' },
  { path: '/agents/new', target: 'create-agent', title: 'Step 1: create an agent', body: 'Give the agent a company profile, products, pricing, policies and tone. Priority (low/normal/high) matters: it is the biggest term in the queue score, so high-priority agents get their documents processed first.' },
  { path: '/agents', target: 'agents', title: 'Your agents', body: 'Open an agent to edit its profile, upload documents, see how many vectors it knows, schedule calls, or copy the public customer-widget link.' },
  { path: '/jobs', target: 'jobs-stats', title: 'Step 2: the HPC job queue', body: 'Every uploaded document becomes a job. The scheduler picks the next job by score = 100 × priority + seconds waited ÷ 10 − predicted runtime: priority first, short jobs early, and waiting jobs slowly rise so nothing starves.' },
  { path: '/jobs', target: 'jobs-table', title: 'Where each job runs', body: 'Small documents (< 8 pages) run in the server process. Larger ones are split across MPI ranks, each using OpenMP threads; on a cluster they go to Slurm. Expand a row to see time per stage and which rank handled which pages.' },
  { path: '/lab', target: 'lab-how', title: 'Step 3: HPC Lab, the training pipeline', body: 'The agent "learns" a document by extracting, cleaning, chunking and embedding it into vectors. Embedding is the heavy step. Normal mode does every page in one process; HPC splits pages across processes and threads.' },
  { path: '/lab', target: 'lab-run', title: 'Compare normal vs HPC yourself', body: 'Pick one of your real uploaded documents, choose MPI ranks and threads, and press Run. The same document is processed normally and then with HPC, on the same machine.' },
  { path: '/lab', target: 'lab-results', title: 'Reading the results', body: 'Speed-up = normal processing time ÷ HPC processing time. Efficiency shows how well the extra cores were used. "Same knowledge" proves both runs produced the same vectors, so HPC only changes speed, not answers.' },
  { path: '/chat', target: 'chat', title: 'Step 4: chat and voice', body: 'Ask a question: the agent searches its vectors (meaning + exact keywords), sends the best passages to Gemini and cites the file and page. Press the microphone to talk; the browser converts speech to text and reads the answer aloud.' },
  { path: '/calls', target: 'calls', title: 'Step 5: outbound calls', body: 'Schedule a call in the customer\'s time zone. Consent is required and calls only go out 09:00–21:00 local time. At the scheduled time Twilio dials; the customer speaks and the same RAG agent answers.' },
  { path: '/', target: 'tour-button', title: 'That is the whole flow', body: 'Create agent → upload documents → HPC turns them into vectors → chats and calls answer from them. Press "App tour" any time to see this again.' },
]

export default function Tour({ open, onClose }) {
  const [step, setStep] = useState(0)
  const [anchor, setAnchor] = useState(null)
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const s = TOUR[step]

  useEffect(() => { if (open) setStep(0) }, [open])
  useEffect(() => {
    if (!open) return undefined
    if (pathname !== s.path) { navigate(s.path); return undefined }
    setAnchor(null)
    let tries = 0
    const t = setInterval(() => {
      const el = document.querySelector(`[data-tour="${s.target}"]`)
      if (el || ++tries > 20) {
        clearInterval(t)
        if (el) el.scrollIntoView({ behavior: 'smooth', block: 'center' })
        setAnchor(el)
      }
    }, 150)
    return () => clearInterval(t)
  }, [open, step, pathname, s, navigate])

  if (!open) return null
  const last = step === TOUR.length - 1
  const card = (
    <Paper elevation={12} sx={{ p: 2.5, maxWidth: 380, borderRadius: 3, border: '2px solid', borderColor: 'primary.main' }}>
      <Typography variant="caption" color="primary">Step {step + 1} of {TOUR.length}</Typography>
      <Typography variant="h6" gutterBottom>{s.title}</Typography>
      <Typography variant="body2" color="text.secondary">{s.body}</Typography>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', mt: 2 }}>
        <Button size="small" onClick={onClose}>Skip</Button>
        <Box>
          <Button size="small" disabled={!step} onClick={() => setStep(step - 1)}>Back</Button>
          <Button size="small" variant="contained" onClick={() => (last ? onClose() : setStep(step + 1))}>{last ? 'Finish' : 'Next'}</Button>
        </Box>
      </Box>
    </Paper>
  )
  return (
    <>
      <Box sx={{ position: 'fixed', inset: 0, bgcolor: 'rgba(0,0,0,.35)', zIndex: 1300, pointerEvents: 'none' }} />
      {anchor ? (
        <Popper open anchorEl={anchor} placement="bottom" sx={{ zIndex: 1301 }} modifiers={[{ name: 'flip', enabled: true }, { name: 'preventOverflow', options: { padding: 12 } }, { name: 'offset', options: { offset: [0, 12] } }]}>
          {card}
        </Popper>
      ) : (
        <Box sx={{ position: 'fixed', top: '50%', left: '50%', transform: 'translate(-50%,-50%)', zIndex: 1301 }}>{card}</Box>
      )}
      {anchor && <HighlightBox el={anchor} />}
    </>
  )
}

function HighlightBox({ el }) {
  const [r, setR] = useState(el.getBoundingClientRect())
  useEffect(() => {
    const update = () => setR(el.getBoundingClientRect())
    update()
    const t = setInterval(update, 200)
    return () => clearInterval(t)
  }, [el])
  return <Box sx={{ position: 'fixed', top: r.top - 6, left: r.left - 6, width: r.width + 12, height: r.height + 12, borderRadius: 3, boxShadow: '0 0 0 3px #e91e63, 0 0 0 9999px rgba(0,0,0,.25)', zIndex: 1300, pointerEvents: 'none' }} />
}
