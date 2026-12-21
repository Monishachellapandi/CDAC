import { useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { AppBar, Box, Breadcrumbs, Button, Divider, Drawer, IconButton, List, ListItemButton, ListItemIcon, ListItemText, Toolbar, Typography, useMediaQuery } from '@mui/material'
import DashboardIcon from '@mui/icons-material/Dashboard'
import SmartToyIcon from '@mui/icons-material/SmartToy'
import AddCircleIcon from '@mui/icons-material/AddCircle'
import ForumIcon from '@mui/icons-material/Forum'
import MemoryIcon from '@mui/icons-material/Memory'
import PhoneInTalkIcon from '@mui/icons-material/PhoneInTalk'
import MenuIcon from '@mui/icons-material/Menu'
import HubIcon from '@mui/icons-material/Hub'
import ScienceIcon from '@mui/icons-material/Science'
import TourIcon from '@mui/icons-material/Tour'
import Tour from './Tour.jsx'
import { coloredShadow, gradients } from '../theme.js'

const WIDTH = 250
export const NAV = [
  { to: '/', label: 'Dashboard', icon: <DashboardIcon /> },
  { to: '/agents', label: 'Agents', icon: <SmartToyIcon /> },
  { to: '/agents/new', label: 'Create Agent', icon: <AddCircleIcon /> },
  { to: '/chat', label: 'Chat & Voice', icon: <ForumIcon /> },
  { to: '/jobs', label: 'HPC Job Queue', icon: <MemoryIcon /> },
  { to: '/lab', label: 'HPC Lab', icon: <ScienceIcon /> },
  { to: '/calls', label: 'Outbound Calls', icon: <PhoneInTalkIcon /> },
]

function Sidenav({ onNavigate }) {
  return (
    <Box sx={{ height: 'calc(100% - 32px)', m: 2, borderRadius: 3, background: gradients.dark, color: '#fff', p: 2, display: 'flex', flexDirection: 'column' }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, px: 1, py: 1.5 }}>
        <HubIcon />
        <Typography variant="subtitle2" fontWeight={700} color="inherit">HPC AI Sales Agent</Typography>
      </Box>
      <Divider sx={{ borderColor: 'rgba(255,255,255,.2)', my: 1 }} />
      <List sx={{ flexGrow: 1 }} data-tour="nav">
        {NAV.map((n) => (
          <ListItemButton
            key={n.to}
            component={NavLink}
            to={n.to}
            end
            onClick={onNavigate}
            sx={{
              borderRadius: 2, mb: 0.5, color: 'rgba(255,255,255,.8)',
              '&.active': { background: gradients.primary, boxShadow: coloredShadow.primary, color: '#fff' },
            }}
          >
            <ListItemIcon sx={{ color: 'inherit', minWidth: 38 }}>{n.icon}</ListItemIcon>
            <ListItemText primary={n.label} slotProps={{ primary: { fontSize: 14, fontWeight: 400 } }} />
          </ListItemButton>
        ))}
      </List>
      <Typography variant="caption" sx={{ opacity: 0.6, px: 1 }}>RAG · MPI · OpenMP · Slurm</Typography>
    </Box>
  )
}

export default function Layout() {
  const desktop = useMediaQuery('(min-width:1200px)')
  const [open, setOpen] = useState(false)
  const [tour, setTour] = useState(() => !localStorage.getItem('tourSeen'))
  const closeTour = () => { localStorage.setItem('tourSeen', '1'); setTour(false) }
  const { pathname } = useLocation()
  const current = [...NAV].sort((a, b) => b.to.length - a.to.length).find((n) => pathname === n.to || (n.to !== '/' && pathname.startsWith(n.to)))
  const title = current?.label || 'Agent'

  return (
    <Box sx={{ display: 'flex', minHeight: '100vh' }}>
      <Drawer
        variant={desktop ? 'permanent' : 'temporary'}
        open={desktop || open}
        onClose={() => setOpen(false)}
        sx={{ width: desktop ? WIDTH : 0, '& .MuiDrawer-paper': { width: WIDTH, background: 'transparent', border: 'none' } }}
      >
        <Sidenav onNavigate={() => setOpen(false)} />
      </Drawer>
      <Box component="main" sx={{ flexGrow: 1, p: 3, minWidth: 0 }}>
        <AppBar position="sticky" color="transparent" elevation={0} sx={{ backdropFilter: 'saturate(200%) blur(30px)', backgroundColor: 'rgba(240,242,245,.8)', borderRadius: 3, mb: 3 }}>
          <Toolbar>
            {!desktop && (
              <IconButton onClick={() => setOpen(true)} edge="start" sx={{ mr: 1 }}><MenuIcon /></IconButton>
            )}
            <Box>
              <Breadcrumbs sx={{ fontSize: 13 }}>
                <Typography variant="caption" color="text.secondary">Pages</Typography>
                <Typography variant="caption" color="text.primary">{title}</Typography>
              </Breadcrumbs>
              <Typography variant="h6">{title}</Typography>
            </Box>
            <Box sx={{ flexGrow: 1 }} />
            <Button data-tour="tour-button" variant="outlined" startIcon={<TourIcon />} onClick={() => setTour(true)}>App tour</Button>
          </Toolbar>
        </AppBar>
        <Outlet />
        <Tour open={tour} onClose={closeTour} />
      </Box>
    </Box>
  )
}
