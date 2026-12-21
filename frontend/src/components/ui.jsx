import { Box, Card, CardContent, Chip, Divider, Typography } from '@mui/material'
import { coloredShadow, gradients } from '../theme.js'

export function IconBox({ color = 'dark', children, size = 64 }) {
  return (
    <Box sx={{ width: size, height: size, borderRadius: 3, display: 'grid', placeItems: 'center', color: '#fff', background: gradients[color], boxShadow: coloredShadow[color] }}>
      {children}
    </Box>
  )
}

export function StatCard({ color, icon, title, value, footer }) {
  return (
    <Card>
      <CardContent sx={{ pb: '12px !important' }}>
        <Box sx={{ display: 'flex', justifyContent: 'space-between', mt: -4.5 }}>
          <IconBox color={color}>{icon}</IconBox>
          <Box sx={{ textAlign: 'right', pt: 3.5 }}>
            <Typography variant="body2" color="text.secondary">{title}</Typography>
            <Typography variant="h4">{value}</Typography>
          </Box>
        </Box>
        <Divider sx={{ my: 1.5 }} />
        <Typography variant="body2" color="text.secondary">{footer}</Typography>
      </CardContent>
    </Card>
  )
}

export function HeaderCard({ color = 'primary', title, subtitle, action, children, ...rest }) {
  return (
    <Card sx={{ mt: 3 }} {...rest}>
      <Box sx={{ mx: 2, mt: -3, px: 2.5, py: 2, borderRadius: 2, background: gradients[color], boxShadow: coloredShadow[color], color: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 2 }}>
        <Box>
          <Typography variant="h6" color="inherit">{title}</Typography>
          {subtitle && <Typography variant="body2" sx={{ opacity: 0.85 }}>{subtitle}</Typography>}
        </Box>
        {action}
      </Box>
      <CardContent>{children}</CardContent>
    </Card>
  )
}

export function ChartCard({ color, title, subtitle, chart }) {
  return (
    <Card sx={{ height: '100%' }}>
      <CardContent>
        <Box sx={{ mt: -5, mb: 2, p: 1.5, height: 220, borderRadius: 2, background: gradients[color], boxShadow: coloredShadow[color] }}>{chart}</Box>
        <Typography variant="h6">{title}</Typography>
        <Typography variant="body2" color="text.secondary">{subtitle}</Typography>
      </CardContent>
    </Card>
  )
}

const STATUS_COLORS = {
  ready: 'success', completed: 'success', running: 'info', processing: 'info', calling: 'info',
  queued: 'warning', scheduled: 'warning', failed: 'error', blocked: 'error', cancelled: 'default',
}

export function StatusChip({ status }) {
  return <Chip size="small" label={status} color={STATUS_COLORS[status] || 'default'} variant={status === 'cancelled' ? 'outlined' : 'filled'} />
}

export const fmtBytes = (b) => (b > 1048576 ? `${(b / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`)
export const fmtSec = (s) => (s == null ? '—' : s < 60 ? `${s.toFixed(1)}s` : `${(s / 60).toFixed(1)}m`)
export const fmtDate = (d) => (d ? new Date(d.endsWith('Z') ? d : `${d}Z`).toLocaleString() : '—')
