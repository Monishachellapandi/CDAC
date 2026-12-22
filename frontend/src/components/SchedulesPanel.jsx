import { useCallback, useEffect, useState } from 'react'
import { Alert, Box, Button, Checkbox, FormControlLabel, Grid, IconButton, MenuItem, Table, TableBody, TableCell, TableHead, TableRow, TextField, Tooltip } from '@mui/material'
import AddIcon from '@mui/icons-material/Add'
import PhoneForwardedIcon from '@mui/icons-material/PhoneForwarded'
import CancelIcon from '@mui/icons-material/Cancel'
import DeleteIcon from '@mui/icons-material/Delete'
import api, { errorMessage } from '../api.js'
import { StatusChip } from './ui.jsx'

export const TIMEZONES = ['Asia/Kolkata', 'America/New_York', 'America/Chicago', 'America/Los_Angeles', 'Europe/London', 'Europe/Berlin', 'Asia/Singapore', 'Asia/Dubai', 'Australia/Sydney']
const E164_PHONE = /^\+[1-9]\d{6,14}$/

const tomorrowAt11 = () => {
  const d = new Date(Date.now() + 86400000)
  d.setHours(11, 0, 0, 0)
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T11:00`
}
export const EMPTY_SCHEDULE = () => ({ contact_name: '', phone: '', timezone: 'Asia/Kolkata', scheduled_local: tomorrowAt11(), purpose: '', consent: false })

export function ScheduleForm({ value, onChange }) {
  const set = (k) => (e) => onChange({ ...value, [k]: k === 'consent' ? e.target.checked : e.target.value })
  return (
    <Grid container spacing={2}>
      <Grid size={{ xs: 12, md: 4 }}><TextField fullWidth size="small" label="Customer name" value={value.contact_name} onChange={set('contact_name')} /></Grid>
      <Grid size={{ xs: 12, md: 4 }}><TextField fullWidth size="small" type="tel" label="Phone (E.164)" placeholder="+919876543210" helperText="Include + and the country code, e.g. +919876543210" error={Boolean(value.phone) && !E164_PHONE.test(value.phone)} value={value.phone} onChange={set('phone')} /></Grid>
      <Grid size={{ xs: 12, md: 4 }}>
        <TextField fullWidth size="small" select label="Customer time zone" value={value.timezone} onChange={set('timezone')}>
          {TIMEZONES.map((t) => <MenuItem key={t} value={t}>{t}</MenuItem>)}
        </TextField>
      </Grid>
      <Grid size={{ xs: 12, md: 4 }}><TextField fullWidth size="small" type="datetime-local" label="Call time (customer's local)" value={value.scheduled_local} onChange={set('scheduled_local')} slotProps={{ inputLabel: { shrink: true } }} /></Grid>
      <Grid size={{ xs: 12, md: 8 }}><TextField fullWidth size="small" label="Purpose" placeholder="your CloudCRM Pro trial" value={value.purpose} onChange={set('purpose')} /></Grid>
      <Grid size={12}>
        <FormControlLabel control={<Checkbox checked={value.consent} onChange={set('consent')} />} label="Customer has given consent to receive automated calls (required)" />
      </Grid>
    </Grid>
  )
}

export default function SchedulesPanel({ agentId }) {
  const [rows, setRows] = useState([])
  const [form, setForm] = useState(EMPTY_SCHEDULE())
  const [error, setError] = useState('')
  const [info, setInfo] = useState('')

  const load = useCallback(() => api.get(`/api/agents/${agentId}/schedules`).then((r) => setRows(r.data)), [agentId])
  useEffect(() => { load() }, [load])

  const act = async (fn) => {
    setError('')
    setInfo('')
    try {
      const r = await fn()
      if (r?.data?.status_detail) setInfo(r.data.status_detail)
      load()
      return true
    } catch (e) {
      setError(errorMessage(e))
      return false
    }
  }
  const add = async () => {
    if (!form.contact_name.trim()) {
      setError('Enter the customer name.')
      return
    }
    if (!E164_PHONE.test(form.phone)) {
      setError('Enter the phone number in E.164 format, including + and the country code.')
      return
    }
    if (!form.consent) {
      setError('Confirm that the customer has consented to automated calls.')
      return
    }
    if (await act(() => api.post(`/api/agents/${agentId}/schedules`, form))) setForm(EMPTY_SCHEDULE())
  }

  return (
    <Box>
      <ScheduleForm value={form} onChange={setForm} />
      <Button variant="contained" startIcon={<AddIcon />} onClick={add} sx={{ mt: 1 }}>Schedule call</Button>
      {error && <Alert severity="error" sx={{ mt: 2 }}>{error}</Alert>}
      {info && <Alert severity="info" sx={{ mt: 2 }}>{info}</Alert>}
      <ScheduleTable rows={rows} act={act} />
    </Box>
  )
}

export function ScheduleTable({ rows, act, showAgent }) {
  return (
    <Table size="small" sx={{ mt: 2 }}>
      <TableHead>
        <TableRow>
          {showAgent && <TableCell>Agent</TableCell>}
          <TableCell>Customer</TableCell><TableCell>Phone</TableCell><TableCell>Local time</TableCell><TableCell>Status</TableCell><TableCell>Detail</TableCell><TableCell align="right">Actions</TableCell>
        </TableRow>
      </TableHead>
      <TableBody>
        {rows.map((s) => (
          <TableRow key={s.id}>
            {showAgent && <TableCell>{s.agent_name}</TableCell>}
            <TableCell sx={{ fontWeight: 500 }}>{s.contact_name}</TableCell>
            <TableCell>{s.phone}</TableCell>
            <TableCell>{s.scheduled_local.replace('T', ' ').slice(0, 16)}<br /><small>{s.timezone}</small></TableCell>
            <TableCell><StatusChip status={s.status} /></TableCell>
            <TableCell sx={{ maxWidth: 280, fontSize: 12, color: 'text.secondary' }}>{s.status_detail}</TableCell>
            <TableCell align="right" sx={{ whiteSpace: 'nowrap' }}>
              <Tooltip title="Call now"><span><IconButton size="small" color="success" disabled={s.status === 'calling'} onClick={() => act(() => api.post(`/api/schedules/${s.id}/call-now`))}><PhoneForwardedIcon fontSize="small" /></IconButton></span></Tooltip>
              <Tooltip title="Cancel"><span><IconButton size="small" disabled={s.status !== 'scheduled'} onClick={() => act(() => api.post(`/api/schedules/${s.id}/cancel`))}><CancelIcon fontSize="small" /></IconButton></span></Tooltip>
              <Tooltip title="Delete"><IconButton size="small" onClick={() => act(() => api.delete(`/api/schedules/${s.id}`))}><DeleteIcon fontSize="small" /></IconButton></Tooltip>
            </TableCell>
          </TableRow>
        ))}
        {!rows.length && <TableRow><TableCell colSpan={7} align="center" sx={{ color: 'text.secondary' }}>No calls scheduled.</TableCell></TableRow>}
      </TableBody>
    </Table>
  )
}
