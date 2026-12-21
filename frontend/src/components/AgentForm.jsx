import { Grid, MenuItem, TextField } from '@mui/material'

export const EMPTY_AGENT = { name: '', company_name: '', description: '', products: '', pricing: '', policies: '', tone: 'friendly', language: 'en-US', greeting: '', priority: 1 }

const LANGS = [['en-US', 'English (US)'], ['en-GB', 'English (UK)'], ['en-IN', 'English (India)'], ['hi-IN', 'Hindi'], ['ta-IN', 'Tamil']]

export default function AgentForm({ value, onChange }) {
  const set = (k) => (e) => onChange({ ...value, [k]: e.target.value })
  const field = (k, label, props = {}) => <TextField fullWidth label={label} value={value[k]} onChange={set(k)} {...props} />
  return (
    <Grid container spacing={2}>
      <Grid size={{ xs: 12, md: 6 }}>{field('name', 'Agent name', { required: true, placeholder: 'Ava' })}</Grid>
      <Grid size={{ xs: 12, md: 6 }}>{field('company_name', 'Company name', { required: true, placeholder: 'Acme Cloud Solutions' })}</Grid>
      <Grid size={12}>{field('description', 'About the company', { multiline: true, minRows: 2 })}</Grid>
      <Grid size={{ xs: 12, md: 6 }}>{field('products', 'Products & services', { multiline: true, minRows: 3 })}</Grid>
      <Grid size={{ xs: 12, md: 6 }}>{field('pricing', 'Pricing', { multiline: true, minRows: 3 })}</Grid>
      <Grid size={12}>{field('policies', 'Policies (refunds, support, warranty…)', { multiline: true, minRows: 2 })}</Grid>
      <Grid size={{ xs: 12, md: 4 }}>
        {field('tone', 'Tone', { select: true, children: ['friendly', 'professional', 'enthusiastic', 'concise'].map((t) => <MenuItem key={t} value={t}>{t}</MenuItem>) })}
      </Grid>
      <Grid size={{ xs: 12, md: 4 }}>
        {field('language', 'Voice language', { select: true, children: LANGS.map(([v, l]) => <MenuItem key={v} value={v}>{l}</MenuItem>) })}
      </Grid>
      <Grid size={{ xs: 12, md: 4 }}>
        {field('priority', 'Processing priority', { select: true, helperText: 'Used by the HPC queue scheduler', children: [[0, 'Low'], [1, 'Normal'], [2, 'High']].map(([v, l]) => <MenuItem key={v} value={v}>{l}</MenuItem>) })}
      </Grid>
      <Grid size={12}>{field('greeting', 'Greeting (optional)', { placeholder: "Hi! I'm Ava from Acme. How can I help you today?" })}</Grid>
    </Grid>
  )
}
