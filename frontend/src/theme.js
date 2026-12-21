import { createTheme } from '@mui/material/styles'

// Material Dashboard inspired palette (Creative Tim): dark sidenav, gradient icon cards, soft shadows.
export const gradients = {
  primary: 'linear-gradient(195deg, #EC407A, #D81B60)',
  dark: 'linear-gradient(195deg, #42424a, #191919)',
  info: 'linear-gradient(195deg, #49a3f1, #1A73E8)',
  success: 'linear-gradient(195deg, #66BB6A, #43A047)',
  warning: 'linear-gradient(195deg, #FFA726, #FB8C00)',
  error: 'linear-gradient(195deg, #EF5350, #E53935)',
}

export const coloredShadow = {
  primary: '0 4px 20px 0 rgba(0,0,0,.14), 0 7px 10px -5px rgba(233,30,99,.4)',
  dark: '0 4px 20px 0 rgba(0,0,0,.14), 0 7px 10px -5px rgba(64,64,64,.4)',
  info: '0 4px 20px 0 rgba(0,0,0,.14), 0 7px 10px -5px rgba(0,188,212,.4)',
  success: '0 4px 20px 0 rgba(0,0,0,.14), 0 7px 10px -5px rgba(76,175,80,.4)',
  warning: '0 4px 20px 0 rgba(0,0,0,.14), 0 7px 10px -5px rgba(255,152,0,.4)',
  error: '0 4px 20px 0 rgba(0,0,0,.14), 0 7px 10px -5px rgba(244,67,54,.4)',
}

const theme = createTheme({
  palette: {
    primary: { main: '#e91e63' },
    secondary: { main: '#7b809a' },
    info: { main: '#1A73E8' },
    success: { main: '#4CAF50' },
    warning: { main: '#fb8c00' },
    error: { main: '#F44335' },
    background: { default: '#f0f2f5', paper: '#ffffff' },
    text: { primary: '#344767', secondary: '#7b809a' },
  },
  typography: {
    fontFamily: '"Roboto", "Helvetica", "Arial", sans-serif',
    h4: { fontWeight: 700 },
    h5: { fontWeight: 700 },
    h6: { fontWeight: 700 },
    button: { fontWeight: 700, textTransform: 'uppercase', fontSize: '0.75rem' },
  },
  shape: { borderRadius: 8 },
  components: {
    MuiCard: {
      styleOverrides: {
        root: { borderRadius: 12, boxShadow: '0rem 0.25rem 0.375rem -0.0625rem rgba(20,20,20,.12), 0rem 0.125rem 0.25rem -0.0625rem rgba(20,20,20,.07)', overflow: 'visible' },
      },
    },
    MuiButton: {
      defaultProps: { disableElevation: true },
      styleOverrides: {
        containedPrimary: { background: gradients.primary, boxShadow: coloredShadow.primary },
        root: { borderRadius: 8, padding: '8px 20px' },
      },
    },
    MuiTableCell: {
      styleOverrides: {
        head: { color: '#7b809a', fontSize: '0.7rem', fontWeight: 700, textTransform: 'uppercase', opacity: 0.8 },
        root: { borderBottom: '1px solid #f0f2f5' },
      },
    },
    MuiChip: { styleOverrides: { root: { fontWeight: 700, fontSize: '0.7rem' } } },
  },
})

export default theme
