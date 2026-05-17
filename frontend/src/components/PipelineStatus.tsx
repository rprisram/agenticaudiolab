'use client';

import { PipelineData } from '@/lib/pipeline-reducer';

export default function PipelineStatus({ data }: { data: PipelineData }) {
  const steps = [
    { id: 'indexing', label: 'Knowledge Ingestion', done: data.corpusReady },
    { id: 'agents', label: 'Multi-Agent Scripting', active: data.parallelStarted && !data.audioFilename, done: !!data.audioFilename },
    { id: 'tts', label: 'Neural Audio Synthesis', active: data.totalSentences > 0 && !data.audioFilename, done: !!data.audioFilename }
  ];

  return (
    <div className="glass-card p-8 rounded-3xl relative overflow-hidden">
      {/* Decorative gradient blur */}
      <div className="absolute top-0 right-0 w-64 h-64 bg-indigo-500/10 rounded-full mix-blend-screen filter blur-3xl -translate-y-1/2 translate-x-1/2"></div>
      
      <h2 className="text-2xl font-bold mb-6 flex items-center gap-3">
        Pipeline Orchestration
      </h2>
      
      <div className="space-y-6 relative z-10">
        {steps.map((step, idx) => (
          <div key={step.id} className="flex items-start gap-4">
            <div className="flex flex-col items-center mt-1">
              <div className={`w-6 h-6 rounded-full flex items-center justify-center border-2 transition-all duration-300 ${
                step.done ? 'bg-emerald-500 border-emerald-500 text-white' :
                step.active ? 'border-indigo-400 bg-indigo-500/20 text-indigo-400' :
                'border-slate-700 text-slate-600'
              }`}>
                {step.done ? (
                  <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" /></svg>
                ) : (
                  <span className="text-xs font-bold">{idx + 1}</span>
                )}
              </div>
              {idx < steps.length - 1 && (
                <div className={`w-0.5 h-8 mt-2 transition-all duration-300 ${step.done ? 'bg-emerald-500/50' : 'bg-slate-800'}`}></div>
              )}
            </div>
            <div className="flex-1">
              <h4 className={`font-medium transition-colors ${step.done ? 'text-slate-200' : step.active ? 'text-indigo-300' : 'text-slate-500'}`}>
                {step.label}
              </h4>
              
              {step.id === 'agents' && step.active && (
                <div className="mt-2 space-y-2">
                  {data.agentProgress.slice(-5).map((msg, i) => (
                    <div key={i} className="text-xs text-slate-400 flex items-center gap-2 animate-in slide-in-from-bottom-2 fade-in">
                      <div className="w-1 h-1 rounded-full bg-indigo-500"></div>
                      {msg}
                    </div>
                  ))}
                </div>
              )}

              {step.id === 'tts' && data.totalSentences > 0 && !step.done && (
                <div className="mt-3 space-y-3">
                  <div className="flex justify-between text-xs text-slate-400 mb-1">
                    <span>Synthesizing...</span>
                    <span>{data.completedSentences} / {data.totalSentences}</span>
                  </div>
                  <div className="h-1.5 w-full bg-slate-800 rounded-full overflow-hidden">
                    <div 
                      className="h-full bg-gradient-to-r from-purple-500 to-indigo-500 transition-all duration-300"
                      style={{ width: `${Math.max(5, (data.completedSentences / data.totalSentences) * 100)}%` }}
                    ></div>
                  </div>
                  
                  {/* Show TTS text updates from MCP server */}
                  <div className="mt-2 space-y-2">
                    {data.ttsProgress.slice(-5).map((msg, i) => (
                      <div key={i} className="text-xs text-slate-400 flex items-start gap-2 animate-in slide-in-from-bottom-2 fade-in">
                        <div className="w-1.5 h-1.5 rounded-full bg-purple-500 mt-1.5 shrink-0"></div>
                        <span className="leading-relaxed">{msg}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
