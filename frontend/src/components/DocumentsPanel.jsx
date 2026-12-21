import { useCallback, useEffect, useRef, useState } from 'react'
import { Alert, Box, IconButton, LinearProgress, Table, TableBody, TableCell, TableHead, TableRow, Typography } from '@mui/material'
import CloudUploadIcon from '@mui/icons-material/CloudUpload'
import DeleteIcon from '@mui/icons-material/Delete'
import api, { errorMessage } from '../api.js'
import { StatusChip, fmtBytes, fmtDate } from './ui.jsx'

export const ACCEPT = '.pdf,.txt,.md,.csv'

export function FileDrop({ onFiles, disabled }) {
  const ref = useRef()
  const [over, setOver] = useState(false)
  return (
    <Box
      onDragOver={(e) => { e.preventDefault(); setOver(true) }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => { e.preventDefault(); setOver(false); onFiles([...e.dataTransfer.files]) }}
      onClick={() => !disabled && ref.current.click()}
      sx={{ border: '2px dashed', borderColor: over ? 'primary.main' : '#d2d6da', borderRadius: 2, p: 3, textAlign: 'center', cursor: 'pointer', bgcolor: over ? '#fde4ec' : '#fafafa' }}
    >
      <CloudUploadIcon color="primary" sx={{ fontSize: 40 }} />
      <Typography>Drag & drop company documents or click to browse</Typography>
      <Typography variant="caption" color="text.secondary">PDF, TXT, MD, CSV · up to 50 MB each</Typography>
      <input ref={ref} type="file" hidden multiple accept={ACCEPT} onChange={(e) => { onFiles([...e.target.files]); e.target.value = '' }} />
    </Box>
  )
}

export async function uploadFiles(agentId, files) {
  const form = new FormData()
  files.forEach((f) => form.append('files', f))
  return api.post(`/api/agents/${agentId}/documents`, form)
}

export default function DocumentsPanel({ agentId, onChange }) {
  const [docs, setDocs] = useState([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const load = useCallback(() => api.get(`/api/agents/${agentId}/documents`).then((r) => {
    setDocs(r.data)
    onChange?.(r.data)
  }), [agentId, onChange])
  useEffect(() => {
    load()
    const t = setInterval(load, 2000)
    return () => clearInterval(t)
  }, [load])

  const upload = async (files) => {
    if (!files.length) return
    setBusy(true)
    setError('')
    try {
      await uploadFiles(agentId, files)
      await load()
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }
  const remove = async (id) => {
    try {
      await api.delete(`/api/agents/${agentId}/documents/${id}`)
      load()
    } catch (e) {
      setError(errorMessage(e))
    }
  }

  return (
    <Box>
      <FileDrop onFiles={upload} disabled={busy} />
      {busy && <LinearProgress sx={{ mt: 1 }} />}
      {error && <Alert severity="error" sx={{ mt: 2 }}>{error}</Alert>}
      <Table size="small" sx={{ mt: 2 }}>
        <TableHead>
          <TableRow><TableCell>Document</TableCell><TableCell>Size</TableCell><TableCell>Pages</TableCell><TableCell>Chunks</TableCell><TableCell>Status</TableCell><TableCell>Uploaded</TableCell><TableCell /></TableRow>
        </TableHead>
        <TableBody>
          {docs.map((d) => (
            <TableRow key={d.id}>
              <TableCell sx={{ fontWeight: 500 }}>{d.filename}</TableCell>
              <TableCell>{fmtBytes(d.size_bytes)}</TableCell>
              <TableCell>{d.pages}</TableCell>
              <TableCell>{d.chunks}</TableCell>
              <TableCell><StatusChip status={d.status} /></TableCell>
              <TableCell>{fmtDate(d.created_at)}</TableCell>
              <TableCell align="right"><IconButton size="small" disabled={d.status === 'processing'} onClick={() => remove(d.id)}><DeleteIcon fontSize="small" /></IconButton></TableCell>
            </TableRow>
          ))}
          {!docs.length && <TableRow><TableCell colSpan={7} align="center" sx={{ color: 'text.secondary' }}>No documents yet — the agent will answer from its profile only.</TableCell></TableRow>}
        </TableBody>
      </Table>
    </Box>
  )
}
