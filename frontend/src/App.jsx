import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { 
  Play, 
  CheckCircle2, 
  Circle, 
  Loader2, 
  Download, 
  Terminal, 
  UserCheck, 
  FileText, 
  AlertCircle,
  HelpCircle,
  Plus,
  Trash2,
  Sparkles
} from 'lucide-react';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export default function App() {
  const [request, setRequest] = useState('');
  const [threadId, setThreadId] = useState('');
  const [statusData, setStatusData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [polling, setPolling] = useState(false);
  
  // Tasks editing state for human approval
  const [editableTasks, setEditableTasks] = useState([]);
  
  const logEndRef = useRef(null);

  // Poll status endpoint
  useEffect(() => {
    let interval;
    if (polling && threadId) {
      interval = setInterval(async () => {
        try {
          const res = await axios.get(`${API_URL}/agent/status/${threadId}`);
          setStatusData(res.data);
          
          // Populate editable tasks if waiting for approval
          if (res.data.needs_approval && editableTasks.length === 0) {
            setEditableTasks(res.data.tasks || []);
          }
          
          // Stop polling only when the final document is generated
          const isDone = !!res.data.document_path;
          if (isDone) {
            setPolling(false);
          }
        } catch (err) {
          console.error("Error polling agent status:", err);
        }
      }, 1500);
    }
    return () => clearInterval(interval);
  }, [polling, threadId, editableTasks]);

  // Auto scroll logs
  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [statusData?.log_history]);

  const handleStartAgent = async (e) => {
    e.preventDefault();
    if (!request.trim()) return;
    
    setLoading(true);
    setStatusData(null);
    setEditableTasks([]);
    try {
      const res = await axios.post(`${API_URL}/agent`, { request });
      setThreadId(res.data.thread_id);
      setPolling(true);
    } catch (err) {
      alert("Failed to start agent. Make sure the backend is running.");
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleAddTask = () => {
    const newId = editableTasks.length + 1;
    setEditableTasks([
      ...editableTasks,
      { id: newId, name: 'New Section', instructions: 'Details about this section...', status: 'pending', result: '' }
    ]);
  };

  const handleRemoveTask = (index) => {
    const updated = editableTasks.filter((_, idx) => idx !== index);
    // Re-index
    const reindexed = updated.map((t, idx) => ({ ...t, id: idx + 1 }));
    setEditableTasks(reindexed);
  };

  const handleUpdateTaskField = (index, field, value) => {
    const updated = [...editableTasks];
    updated[index][field] = value;
    setEditableTasks(updated);
  };

  const handleApprovePlan = async () => {
    try {
      await axios.post(`${API_URL}/agent/approve/${threadId}`, {
        approved_tasks: editableTasks
      });
      // Clear local edit list and restart poll
      setEditableTasks([]);
      setPolling(true);
      // Immediately fetch status updates
      const res = await axios.get(`${API_URL}/agent/status/${threadId}`);
      setStatusData(res.data);
    } catch (err) {
      alert("Failed to approve plan.");
      console.error(err);
    }
  };

  // Helper to color log types
  const getLogStyle = (type) => {
    switch (type) {
      case 'thought': return 'text-purple-600 bg-purple-50 border-purple-100';
      case 'tool_call': return 'text-amber-700 bg-amber-50 border-amber-100';
      case 'tool_output': return 'text-emerald-700 bg-emerald-50 border-emerald-100';
      case 'warning': return 'text-yellow-700 bg-yellow-50 border-yellow-100';
      case 'error': return 'text-rose-700 bg-rose-50 border-rose-100';
      default: return 'text-slate-700 bg-slate-50 border-slate-100';
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 pb-12">
      {/* Header */}
      <header className="bg-primary-500 text-white shadow-md py-5 px-8 flex justify-between items-center">
        <div className="flex items-center gap-3">
          <Sparkles className="w-6 h-6 text-teal-300 animate-pulse" />
          <h1 className="text-xl font-bold tracking-tight">FluidAI Autonomous Agent</h1>
        </div>
        <div className="text-xs bg-primary-600 px-3 py-1.5 rounded-full text-slate-300 flex items-center gap-1.5 border border-primary-400">
          <span className="w-2 h-2 rounded-full bg-teal-400"></span> Live Agent Monitor
        </div>
      </header>

      <main className="max-w-7xl mx-auto mt-8 px-6 space-y-8">
        
        {statusData?.needs_approval ? (
          /* Human-in-the-loop Focused Validation Mode */
          <div className="max-w-xl mx-auto">
            <div className="bg-white rounded-2xl shadow-md border-2 border-amber-300 p-8 space-y-6">
              <div className="flex justify-between items-center border-b border-slate-100 pb-4">
                <h2 className="text-lg font-bold text-slate-800 flex items-center gap-2">
                  <span className="w-7 h-7 rounded-full bg-amber-100 text-amber-800 flex items-center justify-center text-xs font-bold animate-pulse">!</span>
                  Human-in-the-Loop Validation
                </h2>
                <span className="bg-amber-100 text-amber-800 text-[10px] font-semibold px-2.5 py-1 rounded-full flex items-center gap-1">
                  <AlertCircle className="w-3.5 h-3.5" /> Action Required
                </span>
              </div>
              
              <div className="space-y-4">
                <div>
                  <h3 className="text-sm font-semibold text-slate-800">Proposed Document Plan</h3>
                  <p className="text-xs text-slate-500 mt-1 leading-relaxed">
                    The agent has parsed your request and generated the task steps below. You can customize, rename, or add instructions before executing the run.
                  </p>
                </div>
                
                <div className="space-y-3 max-h-[280px] overflow-y-auto pr-1">
                  {editableTasks.map((task, index) => (
                    <div key={index} className="border border-slate-200 rounded-xl p-3.5 space-y-2 relative bg-slate-50">
                      <div className="flex justify-between items-center">
                        <span className="text-xs font-semibold text-primary-500">Section {task.id}</span>
                        <button 
                          onClick={() => handleRemoveTask(index)}
                          className="text-slate-400 hover:text-rose-500 transition"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                      <input
                        type="text"
                        value={task.name}
                        onChange={(e) => handleUpdateTaskField(index, 'name', e.target.value)}
                        className="w-full text-xs font-semibold p-2 border border-slate-200 rounded-xl bg-white"
                        placeholder="Section Title"
                      />
                      <textarea
                        value={task.instructions}
                        onChange={(e) => handleUpdateTaskField(index, 'instructions', e.target.value)}
                        className="w-full text-xs p-2 border border-slate-200 rounded-xl bg-white h-16"
                        placeholder="Instructions"
                      />
                    </div>
                  ))}
                </div>
                
                <div className="flex gap-3 pt-2">
                  <button
                    onClick={handleAddTask}
                    className="flex-1 border border-dashed border-slate-300 hover:border-slate-400 text-slate-600 py-3 rounded-xl text-xs font-medium flex justify-center items-center gap-1.5 transition"
                  >
                    <Plus className="w-4 h-4" /> Add Section
                  </button>
                  <button
                    onClick={handleApprovePlan}
                    className="flex-1 bg-emerald-500 hover:bg-emerald-600 text-white py-3 rounded-xl text-xs font-semibold flex justify-center items-center gap-1.5 transition shadow-sm"
                  >
                    <CheckCircle2 className="w-4 h-4" /> Approve & Run
                  </button>
                </div>
              </div>
            </div>
          </div>
        ) : (
          /* Standard Horizontal Sequence (Input -> Task List -> Output) */
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            
            {/* Step 1: Input Request */}
            <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6 flex flex-col justify-between min-h-[380px]">
              <div>
                <h2 className="text-lg font-semibold mb-4 text-slate-800 flex items-center gap-2">
                  <span className="w-6 h-6 rounded-full bg-primary-100 text-primary-600 flex items-center justify-center text-xs font-bold">1</span>
                  Document Request
                </h2>
                <form onSubmit={handleStartAgent} className="space-y-4">
                  <div>
                    <label className="block text-xs font-medium text-slate-500 uppercase tracking-wider mb-2">
                      What document do you want to build?
                    </label>
                    <textarea
                      className="w-full min-h-[140px] p-3.5 border border-slate-200 rounded-xl focus:ring-2 focus:ring-primary-500 focus:border-primary-500 text-sm placeholder:text-slate-400"
                      placeholder="Example: Create a project kickoff meeting minutes document for a new mobile banking app project..."
                      value={request}
                      onChange={(e) => setRequest(e.target.value)}
                      disabled={polling || loading}
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={polling || loading || !request.trim()}
                    className="w-full bg-primary-500 hover:bg-primary-600 text-white font-medium py-3 px-4 rounded-xl shadow-sm transition disabled:opacity-50 flex justify-center items-center gap-2"
                  >
                    {loading ? (
                      <Loader2 className="w-5 h-5 animate-spin" />
                    ) : (
                      <>
                        <Play className="w-4 h-4 fill-current" />
                        Start Agent Runner
                      </>
                    )}
                  </button>
                </form>
              </div>
            </div>

            {/* Step 2: Task Plan Dashboard (Static / Active Execution View) */}
            <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6 flex flex-col justify-between min-h-[380px]">
              <div>
                <div className="flex justify-between items-center mb-4">
                  <h2 className="text-lg font-semibold text-slate-800 flex items-center gap-2">
                    <span className="w-6 h-6 rounded-full bg-primary-100 text-primary-600 flex items-center justify-center text-xs font-bold">2</span>
                    Task Checklist & Plan
                  </h2>
                </div>

                {!statusData ? (
                  <div className="flex flex-col items-center justify-center text-center h-[240px] border border-dashed border-slate-200 rounded-2xl text-slate-400 p-4">
                    <UserCheck className="w-10 h-10 mb-2 opacity-40 text-slate-300" />
                    <p className="text-xs">Once you submit a request, the planner's checklist will appear here.</p>
                  </div>
                ) : (
                  <div className="space-y-2.5 max-h-[250px] overflow-y-auto pr-1">
                    {statusData.tasks && statusData.tasks.length > 0 ? (
                      statusData.tasks.map((task, idx) => (
                        <div 
                          key={idx} 
                          className={`flex gap-2.5 p-2.5 rounded-xl border transition ${
                            idx === statusData.current_task_idx && polling
                              ? 'bg-primary-50 border-primary-200' 
                              : 'border-slate-100 hover:bg-slate-50'
                          }`}
                        >
                          <div className="mt-0.5 shrink-0">
                            {task.status === 'completed' ? (
                              <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                            ) : idx === statusData.current_task_idx && polling ? (
                              <Loader2 className="w-4 h-4 text-primary-500 animate-spin" />
                            ) : (
                              <Circle className="w-4 h-4 text-slate-300" />
                            )}
                          </div>
                          <div>
                            <h4 className="text-xs font-semibold text-slate-800">{task.name}</h4>
                            <p className="text-[10px] text-slate-500 mt-0.5 leading-normal">{task.instructions}</p>
                          </div>
                        </div>
                      ))
                    ) : (
                      <div className="text-center py-6 text-slate-400 text-xs">
                        Generating checklist...
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>

            {/* Step 3: Document Generation Output Card */}
            <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6 flex flex-col justify-between min-h-[380px]">
              <div>
                <h2 className="text-lg font-semibold mb-4 text-slate-800 flex items-center gap-2">
                  <span className="w-6 h-6 rounded-full bg-primary-100 text-primary-600 flex items-center justify-center text-xs font-bold">3</span>
                  Output Generation
                </h2>
                
                {!statusData ? (
                  <div className="flex flex-col items-center justify-center text-center h-[240px] border border-dashed border-slate-200 rounded-2xl text-slate-400 p-4">
                    <FileText className="w-10 h-10 mb-2 opacity-40 text-slate-300" />
                    <p className="text-xs">Once document tasks are completed, the generated file will download here.</p>
                  </div>
                ) : (
                  <div className="space-y-4">
                    {/* Reflection Feedback Warning */}
                    {statusData.critic_feedback && statusData.critic_feedback !== "PASSED" && (
                      <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 flex gap-2.5 text-amber-800">
                        <AlertCircle className="w-4.5 h-4.5 text-amber-600 mt-0.5 shrink-0" />
                        <div>
                          <h4 className="font-semibold text-xs">Editor Critique</h4>
                          <p className="text-[10px] mt-0.5 leading-relaxed">{statusData.critic_feedback.slice(0, 220)}...</p>
                        </div>
                      </div>
                    )}

                    {/* Ready to download */}
                    {statusData.document_path ? (
                      <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-4 flex flex-col justify-between items-stretch gap-3 text-emerald-800">
                        <div>
                          <h4 className="font-semibold text-xs">Word Document Ready!</h4>
                          <p className="text-[10px] mt-0.5">Polished and formatted `.docx` file is compiled.</p>
                        </div>
                        <a
                          href={`${API_URL}/agent/download/${threadId}`}
                          download
                          className="bg-emerald-500 hover:bg-emerald-600 text-white font-medium py-2.5 px-4 rounded-xl text-xs shadow-sm transition flex items-center gap-2 justify-center"
                        >
                          <Download className="w-4 h-4" /> Download .docx
                        </a>
                      </div>
                    ) : (
                      <div className="bg-slate-50 rounded-xl p-6 text-slate-500 text-xs italic text-center h-[120px] flex items-center justify-center border border-slate-100">
                        Waiting for execution to generate document...
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
            
          </div>
        )}
        {/* Live Reasoning Logs at the Bottom */}
        <div className="bg-slate-900 rounded-2xl shadow-xl p-5 border border-slate-800 flex flex-col h-[320px]">
          <div className="flex justify-between items-center border-b border-slate-800 pb-3 mb-3">
            <h2 className="text-sm font-semibold text-slate-200 flex items-center gap-2">
              <Terminal className="w-4 h-4 text-teal-400" />
              Live Reasoning & Execution Logs
            </h2>
            {polling && (
              <div className="flex items-center gap-1.5 text-xs text-teal-400">
                <Loader2 className="w-3.5 h-3.5 animate-spin" /> Agent is executing...
              </div>
            )}
          </div>

          {/* Log Stream Area */}
          <div className="flex-1 overflow-y-auto space-y-2.5 font-mono text-xs pr-1">
            {statusData?.log_history && statusData.log_history.length > 0 ? (
              statusData.log_history.map((log, index) => (
                <div key={index} className={`p-3 rounded-xl border ${getLogStyle(log.type)}`}>
                  <div className="flex justify-between items-center mb-1 text-[10px] opacity-75 font-semibold">
                    <span>[{log.node.toUpperCase()}]</span>
                    <span>{new Date(log.timestamp).toLocaleTimeString()}</span>
                  </div>
                  <div className="whitespace-pre-wrap leading-relaxed">{log.message}</div>
                </div>
              ))
            ) : (
              <div className="h-full flex flex-col items-center justify-center text-slate-500 italic text-center px-4">
                <Terminal className="w-8 h-8 mb-2 opacity-50 text-slate-600" />
                Logs will populate here as the agent reasons, executes tools, and reviews outputs.
              </div>
            )}
            <div ref={logEndRef} />
          </div>
        </div>

      </main>
    </div>
  );
}
