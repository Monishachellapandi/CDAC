import { Route, Routes } from 'react-router-dom'
import Layout from './components/Layout.jsx'
import Dashboard from './pages/Dashboard.jsx'
import Agents from './pages/Agents.jsx'
import CreateAgent from './pages/CreateAgent.jsx'
import AgentDetail from './pages/AgentDetail.jsx'
import Chat from './pages/Chat.jsx'
import Jobs from './pages/Jobs.jsx'
import Calls from './pages/Calls.jsx'
import Widget from './pages/Widget.jsx'
import HpcLab from './pages/HpcLab.jsx'

export default function App() {
  return (
    <Routes>
      <Route path="/widget/:agentId" element={<Widget />} />
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="agents" element={<Agents />} />
        <Route path="agents/new" element={<CreateAgent />} />
        <Route path="agents/:agentId" element={<AgentDetail />} />
        <Route path="chat" element={<Chat />} />
        <Route path="chat/:agentId" element={<Chat />} />
        <Route path="jobs" element={<Jobs />} />
        <Route path="calls" element={<Calls />} />
        <Route path="lab" element={<HpcLab />} />
      </Route>
    </Routes>
  )
}
